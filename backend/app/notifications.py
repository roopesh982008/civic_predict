"""Notification helper with SMS/WhatsApp/Email dispatch hooks.

In the local prototype, notifications are persisted in the DB and logged cleanly.
In production, wire MSG91 / Twilio / WhatsApp Cloud API / Resend in dispatch_external().
"""

from typing import Optional
from sqlalchemy.orm import Session

from .models import Notification


def create_notification(
    db: Session,
    event_type: str,
    title: str,
    message: str,
    user_id: Optional[int] = None,
    target_role: Optional[str] = None,
    channel: str = "in_app",
    related_asset_id: Optional[int] = None,
    related_complaint_id: Optional[int] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        target_role=target_role,
        channel=channel,
        event_type=event_type,
        title=title,
        message=message,
        related_asset_id=related_asset_id,
        related_complaint_id=related_complaint_id,
        is_read=False,
    )
    db.add(notif)
    return notif
