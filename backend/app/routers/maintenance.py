from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session, joinedload

from ..auth import require_roles
from ..config import UPLOAD_DIR
from ..database import get_db
from ..models import Asset, Complaint, MaintenanceRecord, User
from ..notifications import create_notification

router = APIRouter(prefix="/api/maintenance", tags=["maintenance"])


def _save_upload(file: Optional[UploadFile], prefix: str) -> Optional[str]:
    if not file or not file.filename:
        return None
    ext = Path(file.filename).suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        raise HTTPException(status_code=400, detail="Only jpg, jpeg, png, webp images allowed")
    name = f"{prefix}_{uuid.uuid4().hex[:12]}{ext}"
    out = UPLOAD_DIR / name
    out.write_bytes(file.file.read())
    return f"/uploads/{name}"


@router.get("")
def list_maintenance(
    asset_id: Optional[int] = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(MaintenanceRecord).options(
        joinedload(MaintenanceRecord.asset),
        joinedload(MaintenanceRecord.performed_by),
        joinedload(MaintenanceRecord.complaint),
    )
    if asset_id:
        q = q.filter(MaintenanceRecord.asset_id == asset_id)
    rows = q.order_by(MaintenanceRecord.maintenance_date.desc()).limit(limit).all()
    return {
        "total": q.count(),
        "items": [
            {
                "id": m.id,
                "asset_id": m.asset_id,
                "asset_code": m.asset.asset_code if m.asset else None,
                "asset_name": m.asset.name if m.asset else None,
                "asset_type": m.asset.asset_type if m.asset else None,
                "complaint_id": m.complaint_id,
                "complaint_code": m.complaint.complaint_code if m.complaint else None,
                "performed_by_name": m.performed_by.name if m.performed_by else None,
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
            for m in rows
        ],
    }


@router.post("", status_code=201)
def log_maintenance(
    asset_id: int = Form(...),
    action: str = Form(...),
    root_cause: str = Form(...),
    cost_inr: float = Form(0.0),
    contractor: Optional[str] = Form(None),
    complaint_id: Optional[int] = Form(None),
    is_replacement: bool = Form(False),
    resolve_complaint: bool = Form(True),
    notes: Optional[str] = Form(None),
    before_photo: Optional[UploadFile] = File(None),
    after_photo: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("staff", "officer", "super_admin")),
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    before_url = _save_upload(before_photo, "before")
    after_url = _save_upload(after_photo, "after")
    now = datetime.now(timezone.utc)

    record = MaintenanceRecord(
        asset_id=asset.id,
        complaint_id=complaint_id,
        performed_by_id=user.id,
        maintenance_date=now,
        action=action.strip(),
        root_cause=root_cause.strip(),
        cost_inr=float(cost_inr or 0.0),
        contractor=contractor.strip() if contractor else None,
        is_replacement=is_replacement,
        before_photo_url=before_url,
        after_photo_url=after_url,
        notes=notes,
        created_at=now,
    )
    db.add(record)

    if is_replacement:
        asset.status = "active"

    if complaint_id and resolve_complaint:
        comp = db.query(Complaint).filter(Complaint.id == complaint_id).first()
        if comp:
            comp.status = "resolved"
            comp.resolved_at = now
            if not comp.assigned_to_id:
                comp.assigned_to_id = user.id
            if not comp.assigned_at:
                comp.assigned_at = now
            if not comp.in_progress_at:
                comp.in_progress_at = now
            create_notification(
                db=db,
                user_id=comp.user_id,
                channel="sms",
                event_type="complaint_status",
                title=f"Issue Resolved: {comp.complaint_code}",
                message=f"Maintenance completed on #{asset.asset_code} ({action.strip()}). Thank you for helping keep the city safe.",
                related_asset_id=asset.id,
                related_complaint_id=comp.id,
            )

    db.commit()
    db.refresh(record)
    return {
        "id": record.id,
        "asset_id": record.asset_id,
        "asset_code": asset.asset_code,
        "complaint_id": record.complaint_id,
        "action": record.action,
        "root_cause": record.root_cause,
        "cost_inr": record.cost_inr,
        "is_replacement": record.is_replacement,
        "before_photo_url": record.before_photo_url,
        "after_photo_url": record.after_photo_url,
        "maintenance_date": record.maintenance_date.isoformat(),
    }
