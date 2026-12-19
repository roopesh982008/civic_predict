import csv
from datetime import datetime, timezone
import io
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from ..auth import require_roles
from ..database import get_db
from ..models import Asset, Complaint, MaintenanceRecord, RiskScore, ScoringRun, User, Ward

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _latest_scores(db: Session) -> dict:
    latest = {}
    for rs in db.query(RiskScore).order_by(RiskScore.computed_at.desc()).all():
        if rs.asset_id not in latest:
            latest[rs.asset_id] = rs
    return latest


@router.get("/summary")
def get_analytics_summary(ward_id: Optional[int] = None, db: Session = Depends(get_db)):
    asset_q = db.query(Asset).options(joinedload(Asset.ward))
    comp_q = db.query(Complaint).options(joinedload(Complaint.ward), joinedload(Complaint.asset))
    if ward_id:
        asset_q = asset_q.filter(Asset.ward_id == ward_id)
        comp_q = comp_q.filter(Complaint.ward_id == ward_id)

    assets = asset_q.all()
    asset_ids = {a.id for a in assets}
    complaints = comp_q.all()
    maintenance = [m for m in db.query(MaintenanceRecord).all() if m.asset_id in asset_ids]
    latest = _latest_scores(db)

    open_complaints = sum(1 for c in complaints if c.status != "resolved")
    resolved_complaints = [c for c in complaints if c.status == "resolved" and c.resolved_at and c.created_at]
    res_hours = []
    for c in resolved_complaints:
        r_dt = c.resolved_at if c.resolved_at.tzinfo else c.resolved_at.replace(tzinfo=timezone.utc)
        c_dt = c.created_at if c.created_at.tzinfo else c.created_at.replace(tzinfo=timezone.utc)
        dt = (r_dt - c_dt).total_seconds() / 3600.0
        if 0 < dt < 720:
            res_hours.append(dt)
    avg_res_hours = round(sum(res_hours) / len(res_hours), 1) if res_hours else 0.0

    critical_assets = sum(1 for a in assets if latest.get(a.id) and latest[a.id].risk_level == "critical")
    high_assets = sum(1 for a in assets if latest.get(a.id) and latest[a.id].risk_level == "high")
    replace_recs = sum(1 for a in assets if latest.get(a.id) and latest[a.id].recommendation == "replace")
    repeat_failures = sum(1 for c in complaints if c.is_repeat_failure)
    total_maint_spend = sum(float(m.cost_inr or 0.0) for m in maintenance)

    # Estimated savings from proactive replacement of chronic assets (avoiding repeat visits)
    estimated_annual_savings = 0.0
    for a in assets:
        rs = latest.get(a.id)
        if rs and rs.recommendation == "replace":
            estimated_annual_savings += max(0.0, (a.avg_repair_cost_inr or 2500.0) * 4.5)

    # By ward
    wards = db.query(Ward).all()
    by_ward = []
    for w in wards:
        wc = [c for c in complaints if c.ward_id == w.id]
        wa = [a for a in assets if a.ward_id == w.id]
        wscores = [latest[a.id].score for a in wa if a.id in latest]
        if ward_id and w.id != ward_id:
            continue
        by_ward.append(
            {
                "ward_id": w.id,
                "ward_code": w.code,
                "ward_name": w.name,
                "complaints": len(wc),
                "open": sum(1 for c in wc if c.status != "resolved"),
                "assets": len(wa),
                "avg_risk": round(sum(wscores) / len(wscores), 1) if wscores else 0.0,
            }
        )

    # By category
    cat_map = {}
    for c in complaints:
        cat_map[c.category] = cat_map.get(c.category, 0) + 1
    by_category = [
        {"category": k, "label": k.title(), "count": v}
        for k, v in sorted(cat_map.items(), key=lambda x: x[1], reverse=True)
    ]

    # Monthly trend (last 12 months)
    month_buckets = {}
    for c in complaints:
        if not c.created_at:
            continue
        ym = c.created_at.strftime("%Y-%m")
        if ym not in month_buckets:
            month_buckets[ym] = {"month": ym, "streetlight": 0, "pothole": 0, "drain": 0, "total": 0}
        month_buckets[ym][c.category] = month_buckets[ym].get(c.category, 0) + 1
        month_buckets[ym]["total"] += 1
    monthly_trend = sorted(month_buckets.values(), key=lambda x: x["month"])[-12:]

    # Status distribution
    status_counts = {"submitted": 0, "assigned": 0, "in_progress": 0, "resolved": 0}
    for c in complaints:
        status_counts[c.status] = status_counts.get(c.status, 0) + 1

    # Risk distribution
    risk_dist = {"low": 0, "moderate": 0, "high": 0, "critical": 0}
    for a in assets:
        rs = latest.get(a.id)
        if rs:
            risk_dist[rs.risk_level] = risk_dist.get(rs.risk_level, 0) + 1

    # Repeat-failure hotspots (top 8 assets)
    asset_comp_counts = {}
    for c in complaints:
        asset_comp_counts[c.asset_id] = asset_comp_counts.get(c.asset_id, 0) + 1
    top_assets = sorted(assets, key=lambda a: (latest[a.id].score if a.id in latest else 0.0), reverse=True)[:8]
    repeat_hotspots = [
        {
            "asset_id": a.id,
            "asset_code": a.asset_code,
            "name": a.name,
            "asset_type": a.asset_type,
            "ward_code": a.ward.code if a.ward else None,
            "complaints": asset_comp_counts.get(a.id, 0),
            "score": latest[a.id].score if a.id in latest else 0.0,
            "recommendation": latest[a.id].recommendation if a.id in latest else "monitor",
        }
        for a in top_assets
    ]

    latest_run = db.query(ScoringRun).order_by(ScoringRun.created_at.desc()).first()

    return {
        "kpis": {
            "total_assets": len(assets),
            "total_complaints": len(complaints),
            "open_complaints": open_complaints,
            "avg_resolution_hours": avg_res_hours,
            "critical_assets": critical_assets,
            "high_risk_assets": high_assets,
            "replace_recommendations": replace_recs,
            "repeat_failure_rate_pct": round((repeat_failures / max(1, len(complaints))) * 100.0, 1),
            "total_maintenance_spend_inr": round(total_maint_spend, 0),
            "estimated_annual_savings_inr": round(estimated_annual_savings, 0),
        },
        "by_ward": by_ward,
        "by_category": by_category,
        "monthly_trend": monthly_trend,
        "status_distribution": [{"status": k, "count": v} for k, v in status_counts.items()],
        "risk_distribution": [{"level": k, "count": v} for k, v in risk_dist.items()],
        "repeat_hotspots": repeat_hotspots,
        "hotspot_clusters": latest_run.hotspot_clusters if latest_run else [],
        "model_metrics": latest_run.model_metrics if latest_run else None,
        "last_scored_at": latest_run.created_at.isoformat() if latest_run else None,
    }


@router.get("/export/priority.csv")
def export_priority_csv(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("officer", "super_admin")),
):
    latest = _latest_scores(db)
    assets = db.query(Asset).options(joinedload(Asset.ward)).all()
    assets.sort(key=lambda a: (latest[a.id].score if a.id in latest else 0.0), reverse=True)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Asset Code", "Asset Name", "Type", "Ward", "Risk Score",
        "Rule Score", "ML 30d Failure Prob", "Risk Level", "Recommendation",
        "Reason", "Replacement Cost (INR)", "Status",
    ])
    for a in assets:
        rs = latest.get(a.id)
        if not rs:
            continue
        writer.writerow([
            a.asset_code, a.name, a.asset_type, a.ward.name if a.ward else "",
            rs.score, rs.rule_score, f"{(rs.ml_probability_30d or 0) * 100:.1f}%",
            rs.risk_level, rs.recommendation, rs.recommendation_reason,
            a.replacement_cost_inr, a.status,
        ])

    output.seek(0)
    filename = f"civicpredict_priority_report_{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/complaints.csv")
def export_complaints_csv(
    ward_id: Optional[int] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("officer", "super_admin")),
):
    q = db.query(Complaint).options(joinedload(Complaint.asset), joinedload(Complaint.ward))
    if ward_id:
        q = q.filter(Complaint.ward_id == ward_id)
    if category:
        q = q.filter(Complaint.category == category)
    if status:
        q = q.filter(Complaint.status == status)

    output = io.StringIO()
    writer = csv.writer(output)
    # Note: citizen phone numbers intentionally omitted for privacy!
    writer.writerow([
        "Complaint Code", "Asset Code", "Ward", "Category", "Title",
        "Severity", "Status", "Upvotes", "Repeat Failure", "Contractor", "Created At", "Resolved At",
    ])
    for c in q.order_by(Complaint.created_at.desc()).limit(2000).all():
        writer.writerow([
            c.complaint_code, c.asset.asset_code if c.asset else "", c.ward.code if c.ward else "",
            c.category, c.title, c.severity, c.status, c.upvotes,
            "Yes" if c.is_repeat_failure else "No", c.contractor_name or "",
            c.created_at.isoformat() if c.created_at else "",
            c.resolved_at.isoformat() if c.resolved_at else "",
        ])

    output.seek(0)
    filename = f"civicpredict_complaints_{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
