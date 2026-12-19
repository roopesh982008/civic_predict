from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional
import uuid
import sys

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session, joinedload

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ..auth import get_current_user, get_current_user_optional, mask_phone, require_roles
from ..config import DUPLICATE_RADIUS_METERS, UPLOAD_DIR
from ..database import get_db
from ..geo import bbox_degrees, find_nearest_asset, haversine_meters
from ..models import Asset, Complaint, ComplaintUpvote, Department, User, Ward
from ..notifications import create_notification
from ..schemas import ComplaintAssign, ComplaintStatusUpdate
from ml_service.photo_analyzer import analyze_report

router = APIRouter(prefix="/api/complaints", tags=["complaints"])


def _serialize_complaint(c: Complaint, viewer: Optional[User] = None, include_reporter_masked: bool = True) -> dict:
    # Privacy guarantee (Section 10 of PDF): never expose raw citizen phone numbers
    return {
        "id": c.id,
        "complaint_code": c.complaint_code,
        "category": c.category,
        "title": c.title,
        "description": c.description,
        "photo_url": c.photo_url,
        "ai_verified_category": c.ai_verified_category,
        "ai_confidence": c.ai_confidence,
        "lat": c.lat,
        "lng": c.lng,
        "severity": c.severity,
        "status": c.status,
        "upvotes": c.upvotes,
        "is_repeat_failure": c.is_repeat_failure,
        "source": c.source,
        "asset_id": c.asset_id,
        "asset_code": c.asset.asset_code if c.asset else None,
        "asset_name": c.asset.name if c.asset else None,
        "ward_id": c.ward_id,
        "ward_name": c.ward.name if c.ward else None,
        "ward_code": c.ward.code if c.ward else None,
        "reporter_name": c.reporter.name if c.reporter else "Citizen",
        "reporter_phone_masked": mask_phone(c.reporter.phone) if (include_reporter_masked and c.reporter) else None,
        "assigned_to_id": c.assigned_to_id,
        "assigned_to_name": c.assignee.name if c.assignee else None,
        "contractor_name": c.contractor_name,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "assigned_at": c.assigned_at.isoformat() if c.assigned_at else None,
        "in_progress_at": c.in_progress_at.isoformat() if c.in_progress_at else None,
        "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None,
    }


def _find_nearest_ward(db: Session, lat: float, lng: float) -> Ward:
    wards = db.query(Ward).all()
    if not wards:
        raise HTTPException(status_code=400, detail="No wards configured")
    return min(wards, key=lambda w: haversine_meters(lat, lng, w.center_lat, w.center_lng))


@router.get("/nearby-check")
def check_nearby_duplicates(
    lat: float,
    lng: float,
    category: Optional[str] = None,
    radius_m: float = Query(DUPLICATE_RADIUS_METERS, ge=5, le=500),
    db: Session = Depends(get_db),
):
    """Spatial duplicate & asset-matching check within ~20-30m (PostGIS ST_DWithin equivalent)."""
    min_lat, max_lat, min_lng, max_lng = bbox_degrees(lat, lng, radius_m)

    comp_q = db.query(Complaint).options(joinedload(Complaint.asset), joinedload(Complaint.ward)).filter(
        Complaint.status != "resolved",
        Complaint.lat.between(min_lat, max_lat),
        Complaint.lng.between(min_lng, max_lng),
    )
    if category:
        comp_q = comp_q.filter(Complaint.category == category)

    duplicates = []
    for c in comp_q.all():
        d = haversine_meters(lat, lng, c.lat, c.lng)
        if d <= radius_m:
            item = _serialize_complaint(c, include_reporter_masked=False)
            item["distance_m"] = round(d, 1)
            duplicates.append(item)
    duplicates.sort(key=lambda x: x["distance_m"])

    asset_q = db.query(Asset).filter(
        Asset.lat.between(min_lat, max_lat),
        Asset.lng.between(min_lng, max_lng),
    )
    if category:
        asset_q = asset_q.filter(Asset.asset_type == category)
    nearest_asset, asset_dist = find_nearest_asset(asset_q.all(), lat, lng, radius_m, asset_type=category)

    return {
        "radius_m": radius_m,
        "has_duplicates": len(duplicates) > 0,
        "duplicates": duplicates[:5],
        "matched_asset": (
            {
                "id": nearest_asset.id,
                "asset_code": nearest_asset.asset_code,
                "name": nearest_asset.name,
                "asset_type": nearest_asset.asset_type,
                "distance_m": asset_dist,
            }
            if nearest_asset
            else None
        ),
    }


@router.get("/nearby")
def list_nearby_public(
    lat: float = 12.9716,
    lng: float = 77.6412,
    radius_m: float = Query(1200.0, ge=100, le=10000),
    category: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    min_lat, max_lat, min_lng, max_lng = bbox_degrees(lat, lng, radius_m)
    q = db.query(Complaint).options(joinedload(Complaint.asset), joinedload(Complaint.ward)).filter(
        Complaint.lat.between(min_lat, max_lat),
        Complaint.lng.between(min_lng, max_lng),
    )
    if category:
        q = q.filter(Complaint.category == category)

    items = []
    for c in q.order_by(Complaint.created_at.desc()).limit(250).all():
        d = haversine_meters(lat, lng, c.lat, c.lng)
        if d <= radius_m:
            row = _serialize_complaint(c, include_reporter_masked=False)
            row["distance_m"] = round(d, 0)
            items.append(row)
    items.sort(key=lambda x: (x["status"] == "resolved", x["distance_m"]))
    return {"items": items[:limit], "total": len(items)}


@router.get("")
def list_complaints(
    ward_id: Optional[int] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    mine: bool = False,
    assigned_to_me: bool = False,
    asset_id: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    viewer: Optional[User] = Depends(get_current_user_optional),
):
    q = db.query(Complaint).options(
        joinedload(Complaint.asset),
        joinedload(Complaint.ward),
        joinedload(Complaint.reporter),
        joinedload(Complaint.assignee),
    )
    if ward_id:
        q = q.filter(Complaint.ward_id == ward_id)
    if category:
        q = q.filter(Complaint.category == category)
    if status:
        q = q.filter(Complaint.status == status)
    if asset_id:
        q = q.filter(Complaint.asset_id == asset_id)
    if mine and viewer:
        q = q.filter(Complaint.user_id == viewer.id)
    if assigned_to_me and viewer:
        q = q.filter(Complaint.assigned_to_id == viewer.id)
    if date_from:
        try:
            dt = datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc)
            q = q.filter(Complaint.created_at >= dt)
        except ValueError:
            pass
    if date_to:
        try:
            dt = datetime.fromisoformat(date_to).replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            q = q.filter(Complaint.created_at <= dt)
        except ValueError:
            pass
    if search:
        term = f"%{search.strip()}%"
        q = q.filter((Complaint.title.ilike(term)) | (Complaint.complaint_code.ilike(term)) | (Complaint.description.ilike(term)))

    total = q.count()
    rows = q.order_by(Complaint.created_at.desc()).offset(offset).limit(limit).all()
    show_masked_phone = bool(viewer and viewer.role in ("officer", "super_admin", "staff"))
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [_serialize_complaint(r, viewer, include_reporter_masked=show_masked_phone) for r in rows],
    }


@router.post("", status_code=201)
async def create_complaint(
    category: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    lat: float = Form(...),
    lng: float = Form(...),
    severity: Optional[float] = Form(None),
    photo: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if category not in ("streetlight", "pothole", "drain"):
        raise HTTPException(status_code=400, detail="Category must be streetlight, pothole, or drain")

    # 1. Save uploaded photo if provided
    photo_url = None
    saved_path: Optional[Path] = None
    if photo and photo.filename:
        ext = Path(photo.filename).suffix.lower()
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            raise HTTPException(status_code=400, detail="Only jpg, jpeg, png, and webp photos are supported")
        filename = f"cmp_{uuid.uuid4().hex[:12]}{ext}"
        saved_path = UPLOAD_DIR / filename
        data = await photo.read()
        if len(data) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Photo exceeds 10 MB limit")
        saved_path.write_bytes(data)
        photo_url = f"/uploads/{filename}"

    # 2. Match nearest existing asset within ~28m (PostGIS ST_DWithin equivalent)
    min_lat, max_lat, min_lng, max_lng = bbox_degrees(lat, lng, DUPLICATE_RADIUS_METERS * 2)
    candidates = db.query(Asset).filter(
        Asset.asset_type == category,
        Asset.lat.between(min_lat, max_lat),
        Asset.lng.between(min_lng, max_lng),
    ).all()
    matched_asset, matched_dist = find_nearest_asset(candidates, lat, lng, DUPLICATE_RADIUS_METERS, asset_type=category)

    ward = db.query(Ward).filter(Ward.id == matched_asset.ward_id).first() if matched_asset else _find_nearest_ward(db, lat, lng)
    created_new_asset = False
    if matched_asset is None:
        prefix = {"streetlight": "SL", "pothole": "RD", "drain": "DR"}[category]
        dept = db.query(Department).filter(Department.asset_type == category).first()
        code = f"{prefix}-{random_suffix()}"
        matched_asset = Asset(
            asset_code=code,
            name=f"{ward.code} {category.title()} #{code.split('-')[1]}",
            asset_type=category,
            geometry_type="point" if category == "streetlight" else "line",
            lat=lat,
            lng=lng,
            address=f"Auto-registered near {ward.name}",
            install_date=date.today(),
            ward_id=ward.id,
            department_id=dept.id if dept else None,
            status="active",
            expected_lifespan_years=10.0 if category == "streetlight" else (7.0 if category == "pothole" else 15.0),
            replacement_cost_inr=18000.0 if category == "streetlight" else (95000.0 if category == "pothole" else 75000.0),
            avg_repair_cost_inr=2200.0 if category == "streetlight" else (9500.0 if category == "pothole" else 8200.0),
        )
        db.add(matched_asset)
        db.flush()
        created_new_asset = True

    # 3. AI photo/text verification & severity suggestion
    ai = analyze_report(category, title, description, saved_path)
    final_severity = float(severity) if severity is not None else ai["suggested_severity"]
    final_severity = round(max(1.0, min(5.0, final_severity)), 1)

    prior_count = db.query(Complaint).filter(Complaint.asset_id == matched_asset.id).count()
    is_repeat = prior_count >= 1

    cmp_code = f"CMP-{db.query(Complaint).count() + 1001}"
    while db.query(Complaint).filter(Complaint.complaint_code == cmp_code).first():
        cmp_code = f"CMP-{uuid.uuid4().hex[:5].upper()}"

    comp = Complaint(
        complaint_code=cmp_code,
        user_id=user.id,
        asset_id=matched_asset.id,
        ward_id=ward.id,
        category=category,
        title=title.strip(),
        description=description.strip(),
        photo_url=photo_url,
        ai_verified_category=ai["verified_category"],
        ai_confidence=ai["confidence"],
        lat=lat,
        lng=lng,
        severity=final_severity,
        status="submitted",
        upvotes=1,
        is_repeat_failure=is_repeat,
        source="citizen_portal",
    )
    db.add(comp)
    db.flush()

    # Notify officers about new complaint
    create_notification(
        db=db,
        target_role="officer",
        channel="in_app",
        event_type="complaint_status",
        title=f"New {'Repeat ' if is_repeat else ''}Complaint: {cmp_code}",
        message=f"{category.title()} issue linked to #{matched_asset.asset_code} ({ward.code}), severity {final_severity}/5.",
        related_asset_id=matched_asset.id,
        related_complaint_id=comp.id,
    )
    db.commit()
    db.refresh(comp)

    return {
        "complaint": _serialize_complaint(comp, user, include_reporter_masked=False),
        "linked_asset": {
            "id": matched_asset.id,
            "asset_code": matched_asset.asset_code,
            "name": matched_asset.name,
            "created_new": created_new_asset,
            "distance_m": matched_dist,
            "prior_complaints": prior_count,
        },
        "ai_analysis": ai,
    }


def random_suffix() -> str:
    return str(int(uuid.uuid4().int % 8999) + 1000)


@router.post("/{complaint_id}/upvote")
def upvote_complaint(
    complaint_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found")
    existing = db.query(ComplaintUpvote).filter(
        ComplaintUpvote.complaint_id == complaint_id,
        ComplaintUpvote.user_id == user.id,
    ).first()
    if existing:
        return {"upvoted": False, "already_upvoted": True, "upvotes": comp.upvotes}

    db.add(ComplaintUpvote(complaint_id=complaint_id, user_id=user.id))
    comp.upvotes = int(comp.upvotes or 1) + 1
    db.commit()
    return {"upvoted": True, "already_upvoted": False, "upvotes": comp.upvotes}


@router.patch("/{complaint_id}/assign")
def assign_complaint(
    complaint_id: int,
    payload: ComplaintAssign,
    db: Session = Depends(get_db),
    officer: User = Depends(require_roles("officer", "super_admin")),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found")

    if payload.assigned_to_id:
        staff = db.query(User).filter(User.id == payload.assigned_to_id).first()
        if not staff:
            raise HTTPException(status_code=404, detail="Staff user not found")
        comp.assigned_to_id = staff.id
        create_notification(
            db=db,
            user_id=staff.id,
            channel="in_app",
            event_type="assignment",
            title=f"New Task Assigned: {comp.complaint_code}",
            message=f"{comp.title} (Asset #{comp.asset.asset_code if comp.asset else comp.asset_id}) assigned by {officer.name}.",
            related_asset_id=comp.asset_id,
            related_complaint_id=comp.id,
        )

    if payload.contractor_name is not None:
        comp.contractor_name = payload.contractor_name

    if comp.status == "submitted":
        comp.status = "assigned"
        comp.assigned_at = datetime.now(timezone.utc)

    create_notification(
        db=db,
        user_id=comp.user_id,
        channel="sms",
        event_type="complaint_status",
        title=f"Complaint Assigned: {comp.complaint_code}",
        message=f"Your report has been assigned to the maintenance team for resolution.",
        related_asset_id=comp.asset_id,
        related_complaint_id=comp.id,
    )
    db.commit()
    db.refresh(comp)
    return _serialize_complaint(comp, officer)


@router.patch("/{complaint_id}/status")
def update_complaint_status(
    complaint_id: int,
    payload: ComplaintStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("staff", "officer", "super_admin")),
):
    comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Complaint not found")

    now = datetime.now(timezone.utc)
    comp.status = payload.status
    if payload.status == "assigned" and not comp.assigned_at:
        comp.assigned_at = now
    elif payload.status == "in_progress":
        if not comp.assigned_at:
            comp.assigned_at = now
        comp.in_progress_at = now
    elif payload.status == "resolved":
        comp.resolved_at = now

    label = payload.status.replace("_", " ").title()
    create_notification(
        db=db,
        user_id=comp.user_id,
        channel="sms",
        event_type="complaint_status",
        title=f"Status Update: {comp.complaint_code} → {label}",
        message=payload.note or f"Your complaint '{comp.title}' is now marked as {label}.",
        related_asset_id=comp.asset_id,
        related_complaint_id=comp.id,
    )
    db.commit()
    db.refresh(comp)
    return _serialize_complaint(comp, user)
