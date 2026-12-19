from datetime import datetime, timedelta, timezone
import random
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import (
    create_access_token,
    get_current_user,
    hash_otp,
    mask_phone,
    verify_otp_hash,
)
from ..config import DEMO_OTP
from ..database import get_db
from ..models import OtpChallenge, User
from ..schemas import (
    AuthTokenResponse,
    DemoLoginRequest,
    OtpRequest,
    OtpVerify,
    UserOut,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _serialize_user(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        role=user.role,
        name=user.name,
        phone_masked=mask_phone(user.phone),
        email=user.email,
        ward_id=user.ward_id,
        ward_name=user.ward.name if user.ward else None,
        department_id=user.department_id,
        department_name=user.department.name if user.department else None,
        is_active=user.is_active,
    )


@router.post("/otp/request")
def request_otp(payload: OtpRequest, db: Session = Depends(get_db)):
    phone = payload.phone.strip().replace(" ", "")
    # For smooth prototype demos, use DEMO_OTP (123456) so evaluators can test OTP login immediately
    code = DEMO_OTP if DEMO_OTP else f"{random.randint(100000, 999999)}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    challenge = OtpChallenge(
        phone=phone,
        code_hash=hash_otp(phone, code),
        expires_at=expires_at,
        used=False,
    )
    db.add(challenge)
    db.commit()
    return {
        "sent": True,
        "phone_masked": mask_phone(phone),
        "expires_in_seconds": 600,
        "demo_hint": f"Prototype OTP mode active — use code {code} (production uses MSG91/Twilio/Firebase Auth).",
    }


@router.post("/otp/verify", response_model=AuthTokenResponse)
def verify_otp(payload: OtpVerify, db: Session = Depends(get_db)):
    phone = payload.phone.strip().replace(" ", "")
    code = payload.code.strip()

    challenge = (
        db.query(OtpChallenge)
        .filter(OtpChallenge.phone == phone, OtpChallenge.used == False)
        .order_by(OtpChallenge.created_at.desc())
        .first()
    )
    now = datetime.now(timezone.utc)
    if challenge:
        exp = challenge.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now or not verify_otp_hash(phone, code, challenge.code_hash):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired OTP")
        challenge.used = True
    elif code != DEMO_OTP:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active OTP found for this phone")

    user = db.query(User).filter(User.phone == phone).first()
    if not user:
        user = User(
            role="citizen",
            name=(payload.name or "Citizen User").strip(),
            phone=phone,
            is_active=True,
        )
        db.add(user)
        db.flush()

    db.commit()
    db.refresh(user)
    token = create_access_token(user)
    return AuthTokenResponse(access_token=token, user=_serialize_user(user))


@router.post("/demo-login", response_model=AuthTokenResponse)
def demo_login(payload: DemoLoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .filter(User.role == payload.role, User.is_active == True)
        .order_by(User.id.asc())
        .first()
    )
    if not user:
        raise HTTPException(status_code=404, detail=f"No demo account found for role {payload.role}")
    token = create_access_token(user)
    return AuthTokenResponse(access_token=token, user=_serialize_user(user))


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return _serialize_user(user)
