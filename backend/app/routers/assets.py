from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from ..auth import require_roles
from ..database import get_db
from ..models import Asset, Complaint, Department, MaintenanceRecord, RiskScore, User, Ward
from ..schemas import AssetCreate, AssetUpdate

router = APIRouter(prefix="/api/assets", tags=["assets"])


def _latest_scores_map(db: Session) -> dict:
    latest = {}
    for rs in db.query(RiskScore).order_by(RiskScore.computed_at.desc()).all():
        if rs.asset_id not in latest:
            latest[rs.asset_id] = rs
    return latest


def _serialize_asset_summary(a: Asset, rs: Optional[RiskScore], open_cnt: int, total_cnt: int, maint_cnt: int, maint_cost: float) -> dict:
    return {
        "id": a.id,
        "asset_code": a.asset_code,
        "name": a.name,
        "asset_type": a.asset_type,
        "geometry_type": a.geometry_type,
        "lat": a.lat,
        "lng": a.lng,
        "address": a.address,
        "install_date": a.install_date.isoformat() if a.install_date else None,
        "ward_id": a.ward_id,
        "ward_code": a.ward.code if a.ward else None,
        "ward_name": a.ward.name if a.ward else None,
        "department_name": a.department.name if a.department else None,
        "status": a.status,
        "expected_lifespan_years": a.expected_lifespan_years,
        "replacement_cost_inr": a.replacement_cost_inr,
        "avg_repair_cost_inr": a.avg_repair_cost_inr,
        "open_complaints": open_cnt,
        "total_complaints": total_cnt,
        "maintenance_count": maint_cnt,
        "total_repair_cost_inr": round(maint_cost, 0),
        "risk_score": rs.score if rs else 0.0,
        "rule_score": rs.rule_score if rs else 0.0,
        "ml_probability_30d": rs.ml_probability_30d if rs else None,
        "risk_level": rs.risk_level if rs else "low",
        "recommendation": rs.recommendation if rs else "monitor",
        "recommendation_reason": rs.recommendation_reason if rs else "",
        "cluster_id": rs.cluster_id if rs else None,
    }


@router.get("")
def list_assets(
    ward_id: Optional[int] = None,
    asset_type: Optional[str] = None,
    risk_level: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = Query("risk_desc", pattern="^(risk_desc|risk_asc|code|complaints_desc)$"),
    db: Session = Depends(get_db),
):
    q = db.query(Asset).options(joinedload(Asset.ward), joinedload(Asset.department))
    if ward_id:
        q = q.filter(Asset.ward_id == ward_id)
    if asset_type:
        q = q.filter(Asset.asset_type == asset_type)
    if status:
        q = q.filter(Asset.status == status)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter((Asset.asset_code.ilike(term)) | (Asset.name.ilike(term)) | (Asset.address.ilike(term)))

    assets = q.all()
    latest = _latest_scores_map(db)

    open_counts = {}
    total_counts = {}
    for aid, st in db.query(Complaint.asset_id, Complaint.status).all():
        total_counts[aid] = total_counts.get(aid, 0) + 1
        if st != "resolved":
            open_counts[aid] = open_counts.get(aid, 0) + 1

    maint_counts = {}
    maint_costs = {}
    for aid, cost in db.query(MaintenanceRecord.asset_id, MaintenanceRecord.cost_inr).all():
        maint_counts[aid] = maint_counts.get(aid, 0) + 1
        maint_costs[aid] = maint_costs.get(aid, 0.0) + float(cost or 0.0)

    items = []
    for a in assets:
        rs = latest.get(a.id)
        if risk_level and (rs is None or rs.risk_level != risk_level):
            continue
        items.append(
            _serialize_asset_summary(
                a,
                rs,
                open_counts.get(a.id, 0),
                total_counts.get(a.id, 0),
                maint_counts.get(a.id, 0),
                maint_costs.get(a.id, 0.0),
            )
        )

    if sort_by == "risk_desc":
        items.sort(key=lambda x: x["risk_score"], reverse=True)
    elif sort_by == "risk_asc":
        items.sort(key=lambda x: x["risk_score"])
    elif sort_by == "complaints_desc":
        items.sort(key=lambda x: x["total_complaints"], reverse=True)
    else:
        items.sort(key=lambda x: x["asset_code"])

    return {"total": len(items), "items": items}


@router.get("/{asset_id}")
def get_asset_detail(asset_id: int, db: Session = Depends(get_db)):
    asset = (
        db.query(Asset)
        .options(joinedload(Asset.ward), joinedload(Asset.department))
        .filter(Asset.id == asset_id)
        .first()
    )
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    complaints = (
        db.query(Complaint)
        .filter(Complaint.asset_id == asset_id)
        .order_by(Complaint.created_at.desc())
        .all()
    )
    maintenance = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.asset_id == asset_id)
        .order_by(MaintenanceRecord.maintenance_date.desc())
        .all()
    )
    risk_history = (
        db.query(RiskScore)
        .filter(RiskScore.asset_id == asset_id)
        .order_by(RiskScore.computed_at.desc())
        .limit(12)
        .all()
    )
    latest_rs = risk_history[0] if risk_history else None
    total_maint_cost = sum(float(m.cost_inr or 0.0) for m in maintenance)
    open_cnt = sum(1 for c in complaints if c.status != "resolved")

    summary = _serialize_asset_summary(
        asset, latest_rs, open_cnt, len(complaints), len(maintenance), total_maint_cost
    )
    summary["latest_risk"] = (
        {
            "score": latest_rs.score,
            "rule_score": latest_rs.rule_score,
            "ml_probability_30d": latest_rs.ml_probability_30d,
            "ml_score": latest_rs.ml_score,
            "risk_level": latest_rs.risk_level,
            "recommendation": latest_rs.recommendation,
            "recommendation_reason": latest_rs.recommendation_reason,
            "factors": latest_rs.factors,
            "cluster_id": latest_rs.cluster_id,
            "model_version": latest_rs.model_version,
            "computed_at": latest_rs.computed_at.isoformat() if latest_rs.computed_at else None,
        }
        if latest_rs
        else None
    )
    summary["risk_history"] = [
        {
            "score": r.score,
            "rule_score": r.rule_score,
            "ml_score": r.ml_score,
            "computed_at": r.computed_at.isoformat() if r.computed_at else None,
        }
        for r in reversed(risk_history)
    ]
    summary["complaints"] = [
        {
            "id": c.id,
            "complaint_code": c.complaint_code,
            "title": c.title,
            "description": c.description,
            "severity": c.severity,
            "status": c.status,
            "upvotes": c.upvotes,
            "photo_url": c.photo_url,
            "is_repeat_failure": c.is_repeat_failure,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None,
        }
        for c in complaints
    ]
    summary["maintenance_records"] = [
        {
            "id": m.id,
            "complaint_id": m.complaint_id,
            "maintenance_date": m.maintenance_date.isoformat() if m.maintenance_date else None,
            "action": m.action,
            "root_cause": m.root_cause,
            "cost_inr": m.cost_inr,
            "contractor": m.contractor,
            "is_replacement": m.is_replacement,
            "before_photo_url": m.before_photo_url,
            "after_photo_url": m.after_photo_url,
            "notes": m.notes,
        }
        for m in maintenance
    ]
    return summary


@router.post("", status_code=201)
def create_asset(
    payload: AssetCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("officer", "super_admin")),
):
    ward = db.query(Ward).filter(Ward.id == payload.ward_id).first()
    if not ward:
        raise HTTPException(status_code=404, detail="Ward not found")

    prefix = {"streetlight": "SL", "pothole": "RD", "drain": "DR"}[payload.asset_type]
    code = payload.asset_code.strip().upper() if payload.asset_code else f"{prefix}-{int(uuid.uuid4().int % 8999) + 1000}"
    if db.query(Asset).filter(Asset.asset_code == code).first():
        raise HTTPException(status_code=400, detail=f"Asset code {code} already exists")

    dept = db.query(Department).filter(Department.asset_type == payload.asset_type).first()
    defaults = {
        "streetlight": (10.0, 18000.0, 2200.0),
        "pothole": (7.0, 95000.0, 9500.0),
        "drain": (15.0, 75000.0, 8200.0),
    }[payload.asset_type]

    asset = Asset(
        asset_code=code,
        name=payload.name.strip(),
        asset_type=payload.asset_type,
        geometry_type=payload.geometry_type,
        lat=payload.lat,
        lng=payload.lng,
        address=payload.address,
        install_date=payload.install_date,
        ward_id=payload.ward_id,
        department_id=dept.id if dept else None,
        status="active",
        expected_lifespan_years=payload.expected_lifespan_years or defaults[0],
        replacement_cost_inr=payload.replacement_cost_inr or defaults[1],
        avg_repair_cost_inr=payload.avg_repair_cost_inr or defaults[2],
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return _serialize_asset_summary(asset, None, 0, 0, 0, 0.0)


@router.patch("/{asset_id}")
def update_asset(
    asset_id: int,
    payload: AssetUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("officer", "super_admin")),
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(asset, field, value)
    db.commit()
    db.refresh(asset)
    return {"id": asset.id, "asset_code": asset.asset_code, "status": asset.status, "name": asset.name}
