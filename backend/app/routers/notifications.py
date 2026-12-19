from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import Notification, User

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    limit: int = 30,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conds = [Notification.user_id == user.id]
    if user.role in ("officer", "super_admin"):
        conds.append(Notification.target_role == "officer")
        conds.append(Notification.target_role == user.role)
    elif user.role == "staff":
        conds.append(Notification.target_role == "staff")

    q = db.query(Notification).filter(or_(*conds)).order_by(Notification.created_at.desc())
    rows = q.limit(limit).all()
    unread = sum(1 for r in rows if not r.is_read)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": r.id,
                "channel": r.channel,
                "event_type": r.event_type,
                "title": r.title,
                "message": r.message,
                "related_asset_id": r.related_asset_id,
                "related_complaint_id": r.related_complaint_id,
                "is_read": r.is_read,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.post("/{notif_id}/read")
def mark_read(
    notif_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    n = db.query(Notification).filter(Notification.id == notif_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/read-all")
def mark_all_read(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conds = [Notification.user_id == user.id]
    if user.role in ("officer", "super_admin"):
        conds.append(Notification.target_role == "officer")
    db.query(Notification).filter(or_(*conds), Notification.is_read == False).update(
        {"is_read": True}, synchronize_session=False
    )
    db.commit()
    return {"ok": True}
