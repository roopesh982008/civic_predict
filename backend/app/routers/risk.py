from pathlib import Path
from typing import Optional
import sys

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ..auth import require_roles
from ..database import get_db
from ..models import Asset, Complaint, MaintenanceRecord, RiskScore, ScoringRun, User
from ..schemas import TriggerScoringRequest
from ml_service.run_scoring import run_scoring_pipeline

router = APIRouter(prefix="/api/risk", tags=["risk"])


def _latest_scores(db: Session) -> dict:
    latest = {}
    for rs in db.query(RiskScore).order_by(RiskScore.computed_at.desc()).all():
        if rs.asset_id not in latest:
            latest[rs.asset_id] = rs
    return latest


@router.get("/map")
def get_risk_map(
    ward_id: Optional[int] = None,
    asset_type: Optional[str] = None,
    min_score: float = Query(0.0, ge=0.0, le=100.0),
    db: Session = Depends(get_db),
):
    q = db.query(Asset).options(joinedload(Asset.ward))
    if ward_id:
        q = q.filter(Asset.ward_id == ward_id)
    if asset_type:
        q = q.filter(Asset.asset_type == asset_type)
    assets = q.all()

    latest = _latest_scores(db)
    open_counts = {}
    for aid, st in db.query(Complaint.asset_id, Complaint.status).all():
        if st != "resolved":
            open_counts[aid] = open_counts.get(aid, 0) + 1

    points = []
    heat_points = []
    counts = {"critical": 0, "high": 0, "moderate": 0, "low": 0}

    for a in assets:
        rs = latest.get(a.id)
        score = rs.score if rs else 0.0
        if score < min_score:
            continue
        level = rs.risk_level if rs else "low"
        counts[level] = counts.get(level, 0) + 1
        points.append(
            {
                "id": a.id,
                "asset_code": a.asset_code,
                "name": a.name,
                "asset_type": a.asset_type,
                "lat": a.lat,
                "lng": a.lng,
                "address": a.address,
                "ward_id": a.ward_id,
                "ward_code": a.ward.code if a.ward else None,
                "ward_name": a.ward.name if a.ward else None,
                "status": a.status,
                "open_complaints": open_counts.get(a.id, 0),
                "score": score,
                "rule_score": rs.rule_score if rs else 0.0,
                "ml_probability_30d": rs.ml_probability_30d if rs else None,
                "ml_score": rs.ml_score if rs else None,
                "risk_level": level,
                "recommendation": rs.recommendation if rs else "monitor",
                "recommendation_reason": rs.recommendation_reason if rs else "",
                "factors": rs.factors if rs else {},
                "cluster_id": rs.cluster_id if rs else None,
                "computed_at": rs.computed_at.isoformat() if rs and rs.computed_at else None,
            }
        )
        heat_points.append([a.lat, a.lng, round(score / 100.0, 3)])

    latest_run = db.query(ScoringRun).order_by(ScoringRun.created_at.desc()).first()
    return {
        "assets": points,
        "heat_points": heat_points,
        "counts": counts,
        "hotspots": latest_run.hotspot_clusters if latest_run and latest_run.hotspot_clusters else [],
        "latest_run": (
            {
                "run_id": latest_run.run_id,
                "mode": latest_run.mode,
                "assets_scored": latest_run.assets_scored,
                "critical_count": latest_run.critical_count,
                "high_count": latest_run.high_count,
                "model_metrics": latest_run.model_metrics,
                "triggered_by": latest_run.triggered_by,
                "duration_ms": latest_run.duration_ms,
                "created_at": latest_run.created_at.isoformat() if latest_run.created_at else None,
            }
            if latest_run
            else None
        ),
    }


@router.get("/priority-list")
def get_priority_list(
    ward_id: Optional[int] = None,
    asset_type: Optional[str] = None,
    recommendation: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(Asset).options(joinedload(Asset.ward))
    if ward_id:
        q = q.filter(Asset.ward_id == ward_id)
    if asset_type:
        q = q.filter(Asset.asset_type == asset_type)
    assets = q.all()

    latest = _latest_scores(db)
    maint_costs = {}
    for aid, cost in db.query(MaintenanceRecord.asset_id, MaintenanceRecord.cost_inr).all():
        maint_costs[aid] = maint_costs.get(aid, 0.0) + float(cost or 0.0)

    items = []
    for a in assets:
        rs = latest.get(a.id)
        if not rs:
            continue
        if recommendation and rs.recommendation != recommendation:
            continue
        raw = rs.factors.get("raw_metrics", {}) if isinstance(rs.factors, dict) else {}
        items.append(
            {
                "asset_id": a.id,
                "asset_code": a.asset_code,
                "name": a.name,
                "asset_type": a.asset_type,
                "ward_code": a.ward.code if a.ward else None,
                "ward_name": a.ward.name if a.ward else None,
                "status": a.status,
                "score": rs.score,
                "rule_score": rs.rule_score,
                "ml_probability_30d": rs.ml_probability_30d,
                "ml_score": rs.ml_score,
                "risk_level": rs.risk_level,
                "recommendation": rs.recommendation,
                "recommendation_reason": rs.recommendation_reason,
                "complaints_last_90d": raw.get("complaints_last_90d", 0),
                "complaints_last_180d": raw.get("complaints_last_180d", 0),
                "repeat_failure_count": raw.get("repeat_failure_count", 0),
                "repair_cost_180d_inr": raw.get("repair_cost_180d_inr", 0),
                "replacement_cost_inr": a.replacement_cost_inr,
                "total_repair_cost_inr": round(maint_costs.get(a.id, 0.0), 0),
                "cluster_id": rs.cluster_id,
                "factors": rs.factors,
            }
        )

    items.sort(key=lambda x: x["score"], reverse=True)
    return {"total": len(items), "items": items[:limit]}


@router.post("/run")
def trigger_scoring(
    payload: TriggerScoringRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("officer", "super_admin")),
):
    result = run_scoring_pipeline(
        db=db,
        mode=payload.mode,
        retrain=payload.retrain,
        monsoon_override=payload.monsoon_override,
        triggered_by=f"manual:{user.name}",
        emit_notifications=True,
    )
    return result


@router.get("/runs")
def list_scoring_runs(limit: int = 15, db: Session = Depends(get_db)):
    runs = db.query(ScoringRun).order_by(ScoringRun.created_at.desc()).limit(limit).all()
    return {
        "items": [
            {
                "run_id": r.run_id,
                "mode": r.mode,
                "assets_scored": r.assets_scored,
                "critical_count": r.critical_count,
                "high_count": r.high_count,
                "model_metrics": r.model_metrics,
                "hotspots_count": len(r.hotspot_clusters or []),
                "triggered_by": r.triggered_by,
                "duration_ms": r.duration_ms,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]
    }
