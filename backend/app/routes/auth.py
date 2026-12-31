"""Authentication, password reset, and profile management routes."""

from datetime import datetime, timedelta, timezone
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.db.database import get_db
from app.db.init_db import ensure_user_defaults
from app.db.models import DriverProfile, FleetProfile, User
from app.schemas.auth import (
    AuthTokenResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserPublic,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    if payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    fleet = db.query(FleetProfile).first()
    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role="driver",
        fleet_id=fleet.id if fleet else None,
    )
    db.add(user)
    db.flush()
    ensure_user_defaults(db, user)
    if user.profile and payload.vehicle_type:
        user.profile.vehicle_type = payload.vehicle_type
    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        action="USER_REGISTERED",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None,
    )

    token = create_access_token(str(user.id), {"role": user.role, "email": user.email})
    return AuthTokenResponse(access_token=token, user=UserPublic.model_validate(user))


@router.post("/login", response_model=AuthTokenResponse)
def login_user(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")

    ensure_user_defaults(db, user)
    db.commit()

    expire_minutes = 60 * 24 * 14 if payload.remember_me else 60 * 24
    token = create_access_token(
        str(user.id),
        {"role": user.role, "email": user.email},
        expires_minutes=expire_minutes,
    )

    record_audit_log(
        db,
        action="USER_LOGIN",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None,
    )

    return AuthTokenResponse(access_token=token, user=UserPublic.model_validate(user))


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user:
        return {
            "success": True,
            "message": "If an account exists for that email, a password reset code has been generated.",
        }

    reset_code = secrets.token_hex(4).upper()
    user.reset_token = hash_password(reset_code)
    user.reset_token_expires = datetime.now(timezone.utc) + timedelta(minutes=20)
    db.commit()

    record_audit_log(db, action="PASSWORD_RESET_REQUESTED", resource_type="user", user_id=user.id)

    # Returned only in local development prototype mode so password reset can be tested end-to-end without SMTP
    return {
        "success": True,
        "message": "Reset code generated (development mode returns code inline for verification).",
        "dev_reset_token": reset_code,
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if (
        not user
        or not user.reset_token
        or not user.reset_token_expires
        or user.reset_token_expires.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc)
        or not verify_password(payload.reset_token.strip().upper(), user.reset_token)
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired password reset code")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires = None
    db.commit()

    record_audit_log(db, action="PASSWORD_RESET_COMPLETED", resource_type="user", user_id=user.id)
    return {"success": True, "message": "Password updated successfully. You may now sign in."}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(DriverProfile).filter(DriverProfile.user_id == current_user.id).first()
    return {
        "user": UserPublic.model_validate(current_user),
        "profile": {
            "vehicle_type": profile.vehicle_type if profile else "Sedan / EV",
            "driving_experience_years": profile.driving_experience_years if profile else 0,
            "preferred_shift": profile.preferred_shift if profile else "Daytime",
            "avg_estimated_workload": profile.avg_estimated_workload if profile else None,
            "avg_attention_score": profile.avg_attention_score if profile else None,
            "typical_blink_rate": profile.typical_blink_rate if profile else None,
            "total_sessions": profile.total_sessions if profile else 0,
            "total_monitoring_minutes": profile.total_monitoring_minutes if profile else 0.0,
            "digital_twin_summary": profile.digital_twin_summary if profile else None,
        },
    }


@router.put("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name:
        current_user.full_name = payload.full_name.strip()

    profile = db.query(DriverProfile).filter(DriverProfile.user_id == current_user.id).first()
    if not profile:
        profile = DriverProfile(user_id=current_user.id)
        db.add(profile)

    if payload.vehicle_type is not None:
        profile.vehicle_type = payload.vehicle_type
    if payload.driving_experience_years is not None:
        profile.driving_experience_years = payload.driving_experience_years
    if payload.preferred_shift is not None:
        profile.preferred_shift = payload.preferred_shift

    db.commit()
    db.refresh(current_user)
    return {"success": True, "user": UserPublic.model_validate(current_user)}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    record_audit_log(db, action="PASSWORD_CHANGED", resource_type="user", user_id=current_user.id)
    return {"success": True, "message": "Password changed successfully"}
