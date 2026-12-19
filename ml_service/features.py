"""Feature builder for CivicPredict Stage 1 (rule-based) and Stage 2 (ML) risk models.

Builds per-asset features from complaints and maintenance history:
1. complaints_last_90d       - Complaint frequency in trailing 90 days
2. repeat_failure_count      - Complaints in last 180 days (or total repeat failures)
3. inv_days_since_repair     - 1 / max(days_since_last_repair, 1) recency stress
4. asset_age_years           - Years since installation (and % of expected lifespan)
5. avg_severity              - Average photo/report severity (1..5)
6. nearby_complaint_density  - Complaints within 150m from nearby assets (last 180d)
7. seasonal_factor           - Monsoon multiplier (higher for drains & roads)
Plus lifecycle cost metrics for repair-vs-replace intelligence.
"""

from datetime import datetime, timezone
import math
from typing import Dict, List, Optional

from sqlalchemy.orm import Session


def _to_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def is_monsoon_season(ref_dt: datetime, override: Optional[bool] = None) -> bool:
    if override is not None:
        return override
    # Typical Indian monsoon months: June through September
    return ref_dt.month in (6, 7, 8, 9)


def seasonal_multiplier(asset_type: str, monsoon: bool) -> float:
    if monsoon:
        if asset_type == "drain":
            return 1.0
        if asset_type == "pothole":
            return 0.85
        return 0.45  # streetlight moisture/short-circuit risk
    else:
        if asset_type == "drain":
            return 0.35
        if asset_type == "pothole":
            return 0.40
        return 0.30


def build_asset_features(
    db: Session,
    ref_time: Optional[datetime] = None,
    monsoon_override: Optional[bool] = None,
    nearby_radius_m: float = 150.0,
) -> List[Dict]:
    from app.models import Asset, Complaint, MaintenanceRecord  # noqa: E402

    now = _to_utc(ref_time) or datetime.now(timezone.utc)
    monsoon = is_monsoon_season(now, monsoon_override)

    assets = db.query(Asset).all()
    complaints = db.query(Complaint).all()
    maintenance = db.query(MaintenanceRecord).all()

    complaints_by_asset: Dict[int, list] = {}
    recent_complaints_pts = []
    for c in complaints:
        complaints_by_asset.setdefault(c.asset_id, []).append(c)
        cdt = _to_utc(c.created_at)
        if cdt and (now - cdt).days <= 180:
            recent_complaints_pts.append((c.asset_id, c.lat, c.lng))

    maint_by_asset: Dict[int, list] = {}
    for m in maintenance:
        maint_by_asset.setdefault(m.asset_id, []).append(m)

    rows: List[Dict] = []
    for a in assets:
        ac = complaints_by_asset.get(a.id, [])
        am = maint_by_asset.get(a.id, [])

        c_30d = 0
        c_90d = 0
        c_180d = 0
        open_c = 0
        severities = []
        upvotes_total = 0

        for c in ac:
            cdt = _to_utc(c.created_at)
            age_days = max(0, (now - cdt).days) if cdt else 999
            if age_days <= 30:
                c_30d += 1
            if age_days <= 90:
                c_90d += 1
            if age_days <= 180:
                c_180d += 1
            if c.status != "resolved":
                open_c += 1
            if c.severity is not None:
                severities.append(float(c.severity))
            upvotes_total += int(c.upvotes or 1)

        total_complaints = len(ac)
        repeat_failures_180d = max(0, c_180d - 1) if c_180d >= 2 else 0
        # Count total historical repair cycles after first failure
        repair_count_180d = 0
        total_repair_cost = 0.0
        repair_cost_180d = 0.0
        last_repair_days = 365
        last_replacement_days = None

        for m in am:
            mdt = _to_utc(m.maintenance_date)
            age_days = max(0, (now - mdt).days) if mdt else 365
            cost = float(m.cost_inr or 0.0)
            total_repair_cost += cost
            if age_days <= 180:
                repair_count_180d += 1
                repair_cost_180d += cost
            if age_days < last_repair_days:
                last_repair_days = age_days
            if m.is_replacement and (last_replacement_days is None or age_days < last_replacement_days):
                last_replacement_days = age_days

        # Effective age resets partially if asset was replaced recently
        install_dt = datetime(a.install_date.year, a.install_date.month, a.install_date.day, tzinfo=timezone.utc)
        raw_age_years = max(0.1, (now - install_dt).days / 365.25)
        age_years = (
            min(raw_age_years, last_replacement_days / 365.25)
            if last_replacement_days is not None
            else raw_age_years
        )
        lifespan = max(1.0, float(a.expected_lifespan_years or 10.0))
        age_ratio = min(1.5, age_years / lifespan)

        # Average severity (1..5), default 1.0 when no complaints
        avg_sev = (sum(severities) / len(severities)) if severities else 1.0

        # Recency stress: 1 / days since last repair (bounded nicely)
        # If there were NO complaints and NO repairs, recency stress should stay low
        if len(am) == 0:
            days_since_last_repair = None
            inv_days_since_repair = 0.0
        else:
            days_since_last_repair = max(1, last_repair_days)
            inv_days_since_repair = 1.0 / days_since_last_repair

        # Nearby complaint density (other assets within 150m in last 180d)
        nearby_count = 0
        for other_asset_id, clat, clng in recent_complaints_pts:
            if other_asset_id == a.id:
                continue
            if abs(clat - a.lat) > 0.002 or abs(clng - a.lng) > 0.002:
                continue
            if _haversine_m(a.lat, a.lng, clat, clng) <= nearby_radius_m:
                nearby_count += 1

        s_factor = seasonal_multiplier(a.asset_type, monsoon)
        replacement_cost = float(a.replacement_cost_inr or 18000.0)
        cost_to_replace_ratio = repair_cost_180d / max(1.0, replacement_cost)

        rows.append(
            {
                "asset_id": a.id,
                "asset_code": a.asset_code,
                "asset_name": a.name,
                "asset_type": a.asset_type,
                "ward_id": a.ward_id,
                "lat": a.lat,
                "lng": a.lng,
                "complaints_last_30d": c_30d,
                "complaints_last_90d": c_90d,
                "complaints_last_180d": c_180d,
                "total_complaints": total_complaints,
                "open_complaints": open_c,
                "repeat_failure_count": max(repeat_failures_180d, max(0, repair_count_180d - 1)),
                "repair_count_180d": repair_count_180d,
                "total_repairs": len(am),
                "days_since_last_repair": days_since_last_repair,
                "inv_days_since_repair": round(inv_days_since_repair, 4),
                "asset_age_years": round(age_years, 2),
                "expected_lifespan_years": lifespan,
                "age_ratio": round(age_ratio, 3),
                "avg_severity": round(avg_sev, 2),
                "upvotes_total": upvotes_total,
                "nearby_complaint_density": nearby_count,
                "seasonal_factor": round(s_factor, 2),
                "monsoon_active": monsoon,
                "total_repair_cost_inr": round(total_repair_cost, 2),
                "repair_cost_180d_inr": round(repair_cost_180d, 2),
                "replacement_cost_inr": round(replacement_cost, 2),
                "cost_to_replace_ratio": round(cost_to_replace_ratio, 3),
            }
        )

    return rows
