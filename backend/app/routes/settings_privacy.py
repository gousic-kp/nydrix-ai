"""Settings, Privacy Centre, and AI Sensor Health Monitor routes."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.cv.face_landmarker import get_vision_analyzer
from app.db.database import get_db
from app.db.models import (
    Alert,
    DriverBaseline,
    DriverProfile,
    MonitoringSession,
    Notification,
    PrivacyPreference,
    Recommendation,
    User,
    UserSetting,
)
from app.schemas.monitoring import PrivacyUpdateRequest, SettingsUpdateRequest
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/v1", tags=["Settings, Privacy & Sensor Health"])


@router.get("/settings")
def get_settings_and_privacy(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = db.query(UserSetting).filter(UserSetting.user_id == current_user.id).first()
    p = db.query(PrivacyPreference).filter(PrivacyPreference.user_id == current_user.id).first()
    if not s:
        s = UserSetting(user_id=current_user.id)
        db.add(s)
    if not p:
        p = PrivacyPreference(user_id=current_user.id)
        db.add(p)
    db.commit()
    db.refresh(s)
    db.refresh(p)

    return {
        "settings": {
            "language": s.language,
            "theme": s.theme,
            "alert_sensitivity": s.alert_sensitivity,
            "sound_enabled": s.sound_enabled,
            "auto_focus_mode": s.auto_focus_mode,
            "focus_mode_threshold": s.focus_mode_threshold,
            "camera_resolution": s.camera_resolution,
            "target_fps": s.target_fps,
        },
        "privacy": {
            "camera_permission_granted": p.camera_permission_granted,
            "local_processing_only": p.local_processing_only,
            "store_video_frames": p.store_video_frames,
            "store_session_metrics": p.store_session_metrics,
            "share_anonymized_fleet_metrics": p.share_anonymized_fleet_metrics,
            "consent_accepted_at": p.consent_accepted_at,
        },
    }


@router.put("/settings")
def update_user_settings(
    payload: SettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = db.query(UserSetting).filter(UserSetting.user_id == current_user.id).first()
    if not s:
        s = UserSetting(user_id=current_user.id)
        db.add(s)
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(s, field, val)
    db.commit()
    db.refresh(s)
    return {"success": True, "settings": payload.model_dump(exclude_none=True)}


@router.put("/privacy")
def update_privacy_preferences(
    payload: PrivacyUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    p = db.query(PrivacyPreference).filter(PrivacyPreference.user_id == current_user.id).first()
    if not p:
        p = PrivacyPreference(user_id=current_user.id)
        db.add(p)
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(p, field, val)
    p.consent_accepted_at = datetime.now(timezone.utc)
    db.commit()
    record_audit_log(db, action="PRIVACY_UPDATED", resource_type="privacy_preferences", user_id=current_user.id)
    return {"success": True}


@router.delete("/privacy/personal-data")
def delete_personal_telemetry_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """User-controlled deletion of all stored sessions, baselines, alerts, recommendations, and notifications."""
    db.query(MonitoringSession).filter(MonitoringSession.user_id == current_user.id).delete()
    db.query(DriverBaseline).filter(DriverBaseline.user_id == current_user.id).delete()
    db.query(Alert).filter(Alert.user_id == current_user.id).delete()
    db.query(Recommendation).filter(Recommendation.user_id == current_user.id).delete()
    db.query(Notification).filter(Notification.user_id == current_user.id).delete()

    profile = db.query(DriverProfile).filter(DriverProfile.user_id == current_user.id).first()
    if profile:
        profile.avg_estimated_workload = None
        profile.avg_attention_score = None
        profile.typical_blink_rate = None
        profile.total_sessions = 0
        profile.total_monitoring_minutes = 0.0
        profile.digital_twin_summary = {"status": "Personal telemetry erased by user"}

    db.commit()
    record_audit_log(db, action="PERSONAL_DATA_DELETED", resource_type="user_telemetry", user_id=current_user.id)
    return {"success": True, "message": "All personal monitoring sessions, baselines, alerts, and notifications have been deleted."}


@router.get("/sensor-health")
def get_sensor_health(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    analyzer = get_vision_analyzer()
    cv_health = analyzer.health_status()
    settings = get_settings()
    privacy = db.query(PrivacyPreference).filter(PrivacyPreference.user_id == current_user.id).first()
    latest_session = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.user_id == current_user.id, MonitoringSession.is_simulated == False)
        .order_by(MonitoringSession.started_at.desc())
        .first()
    )

    return {
        "backend_online": True,
        "database_connected": True,
        "cv_pipeline": cv_health,
        "camera_permission_recorded": privacy.camera_permission_granted if privacy else False,
        "external_integrations": settings.external_integrations,
        "last_live_session_quality": latest_session.data_quality if latest_session else None,
        "last_live_session_at": latest_session.started_at if latest_session else None,
        "system_health": "HEALTHY" if cv_health["model_available"] else "DEGRADED",
        "warning": (
            None
            if cv_health["model_available"]
            else "MediaPipe FaceLandmarker model is unavailable. Live vision metrics cannot be produced."
        ),
    }
