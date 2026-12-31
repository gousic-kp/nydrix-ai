"""Real-Time Eye Tracking, Face Monitoring, and 10-Second Eye-Closure Alert API & WebSocket."""

from datetime import datetime, timezone
import json
from typing import Any, Dict, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.eye_closure_engine import EyeClosureMonitor
from app.core.deps import get_current_user, get_user_from_token_str
from app.cv.face_landmarker import decode_base64_frame, get_vision_analyzer
from app.db.database import SessionLocal, get_db
from app.db.models import (
    Alert,
    DriverBaseline,
    EyeClosureAlert,
    MonitoringSession,
    Notification,
    User,
)
from app.services.emergency_service import trigger_emergency_response

router = APIRouter(tags=["Eye & Face Monitoring"])

# Per-session / per-user live eye-closure state cache
_eye_monitors: Dict[int, EyeClosureMonitor] = {}
_latest_eye_status: Dict[int, Dict[str, Any]] = {}
_latest_face_status: Dict[int, Dict[str, Any]] = {}


def get_eye_monitor(key: int, ear_threshold: float = 0.21) -> EyeClosureMonitor:
    if key not in _eye_monitors:
        _eye_monitors[key] = EyeClosureMonitor(ear_threshold=ear_threshold)
    else:
        _eye_monitors[key].set_ear_threshold(ear_threshold)
    return _eye_monitors[key]


def resolve_user_ear_threshold(db: Session, user_id: int, override_threshold: Optional[float] = None) -> tuple[float, float]:
    """Derive personalized EAR closed-eye threshold from calibrated DriverBaseline."""
    baseline = (
        db.query(DriverBaseline)
        .filter(DriverBaseline.user_id == user_id, DriverBaseline.is_active == True)
        .order_by(DriverBaseline.calibrated_at.desc())
        .first()
    )
    baseline_ear = baseline.baseline_ear if baseline else 0.30
    if override_threshold is not None:
        return max(0.14, min(0.28, float(override_threshold))), baseline_ear
    adaptive = max(0.16, min(0.25, round(baseline_ear * 0.74, 3)))
    return adaptive, baseline_ear


def record_eye_closure_alert(
    db: Session,
    user_id: int,
    session_id: Optional[int],
    event_type: str,
    alert_level: str,
    duration_sec: float,
    message: str,
    tracking_quality: float,
) -> EyeClosureAlert:
    ec_alert = EyeClosureAlert(
        user_id=user_id,
        session_id=session_id,
        event_type=event_type,
        alert_level=alert_level,
        eye_closure_duration=round(duration_sec, 2),
        message=message,
        tracking_quality=round(tracking_quality, 3),
    )
    db.add(ec_alert)

    if session_id:
        sess = db.query(MonitoringSession).filter(MonitoringSession.id == session_id).first()
        if sess:
            sess.alert_count = (sess.alert_count or 0) + 1

        mapped_level = "PERSISTENT" if alert_level == "CRITICAL" else ("HIGH" if alert_level == "WARNING" else "MODERATE")
        db.add(
            Alert(
                session_id=session_id,
                user_id=user_id,
                level=mapped_level,
                category="FATIGUE",
                title=f"Eye Closure {alert_level} ({duration_sec:.1f}s)",
                message=message,
                explanation=f"Continuous bilateral eye closure reached {duration_sec:.1f}s with tracking confidence {int(tracking_quality * 100)}%.",
            )
        )

    db.add(
        Notification(
            user_id=user_id,
            category="safety_warning" if alert_level in ("WARNING", "CRITICAL") else "workload_change",
            severity=alert_level,
            title=f"Eye Closure {alert_level}",
            message=message,
        )
    )
    db.commit()
    db.refresh(ec_alert)
    return ec_alert


class StartEyeMonitoringRequest(BaseModel):
    ear_threshold: Optional[float] = Field(None, ge=0.14, le=0.28)


class StopEyeMonitoringRequest(BaseModel):
    session_id: int


class AcknowledgeEyeAlertRequest(BaseModel):
    alert_id: int


@router.post("/api/monitoring/start")
def start_eye_monitoring(
    payload: StartEyeMonitoringRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sess = MonitoringSession(
        session_code=f"EYE-{uuid.uuid4().hex[:8].upper()}",
        user_id=current_user.id,
        session_type="LIVE_WEBCAM",
        is_simulated=False,
        status="ACTIVE",
        environmental_summary="Live Eye & Face Monitoring",
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)

    ear_thresh, _ = resolve_user_ear_threshold(db, current_user.id, payload.ear_threshold if payload else None)
    _eye_monitors[sess.id] = EyeClosureMonitor(ear_threshold=ear_thresh)

    return {
        "session_id": sess.id,
        "session_code": sess.session_code,
        "ear_threshold": ear_thresh,
        "status": "ACTIVE",
    }


@router.post("/api/monitoring/stop")
def stop_eye_monitoring(
    payload: StopEyeMonitoringRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sess = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.id == payload.session_id, MonitoringSession.user_id == current_user.id)
        .first()
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Monitoring session not found")

    now = datetime.now(timezone.utc)
    started = sess.started_at.replace(tzinfo=timezone.utc) if sess.started_at.tzinfo is None else sess.started_at
    sess.ended_at = now
    sess.duration_seconds = max(1, int((now - started).total_seconds()))
    sess.status = "COMPLETED"
    db.commit()
    _eye_monitors.pop(sess.id, None)
    return {"success": True, "session_id": sess.id, "status": "COMPLETED", "duration_seconds": sess.duration_seconds}


@router.get("/api/monitoring/eye-status")
def get_eye_status(current_user: User = Depends(get_current_user)):
    return _latest_eye_status.get(
        current_user.id,
        {
            "eye_state": "UNCERTAIN",
            "left_eye_state": "UNCERTAIN",
            "right_eye_state": "UNCERTAIN",
            "left_eye_openness": 0.0,
            "right_eye_openness": 0.0,
            "left_ear": 0.0,
            "right_ear": 0.0,
            "mean_ear": 0.0,
            "blink_count": 0,
            "blink_frequency_bpm": 0.0,
            "continuous_closure_seconds": 0.0,
            "warning_level": "NORMAL",
            "tracking_available": False,
            "status_message": "Monitoring standby.",
        },
    )


@router.get("/api/monitoring/face-status")
def get_face_status(current_user: User = Depends(get_current_user)):
    return _latest_face_status.get(
        current_user.id,
        {
            "face_detected": False,
            "eye_landmarks_available": False,
            "tracking_confidence": 0.0,
            "lighting_quality": "UNKNOWN",
            "regions_tracked": [],
        },
    )


@router.get("/api/monitoring/alerts")
def get_eye_alerts(
    session_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(EyeClosureAlert).filter(EyeClosureAlert.user_id == current_user.id)
    if session_id:
        q = q.filter(EyeClosureAlert.session_id == session_id)
    items = q.order_by(EyeClosureAlert.created_at.desc()).limit(100).all()
    return {
        "alerts": [
            {
                "id": a.id,
                "user_id": a.user_id,
                "session_id": a.session_id,
                "event_type": a.event_type,
                "alert_level": a.alert_level,
                "eye_closure_duration": a.eye_closure_duration,
                "message": a.message,
                "tracking_quality": a.tracking_quality,
                "is_acknowledged": a.is_acknowledged,
                "acknowledged_at": a.acknowledged_at,
                "created_at": a.created_at,
            }
            for a in items
        ]
    }


@router.post("/api/monitoring/alerts/acknowledge")
def acknowledge_eye_alert(
    payload: AcknowledgeEyeAlertRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alert = (
        db.query(EyeClosureAlert)
        .filter(EyeClosureAlert.id == payload.alert_id, EyeClosureAlert.user_id == current_user.id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=404, detail="Eye-closure alert not found")
    alert.is_acknowledged = True
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    return {"success": True, "id": alert.id, "is_acknowledged": True, "acknowledged_at": alert.acknowledged_at}


@router.websocket("/ws/eye-monitoring")
async def ws_eye_monitoring(
    websocket: WebSocket,
    token: str = Query(...),
    session_id: Optional[int] = Query(None),
):
    db = SessionLocal()
    try:
        user = get_user_from_token_str(token, db)
        if not user:
            await websocket.close(code=4001, reason="Unauthorized")
            return

        await websocket.accept()
        analyzer = get_vision_analyzer()
        ear_thresh, baseline_ear = resolve_user_ear_threshold(db, user.id)
        monitor_key = session_id if session_id is not None else -user.id
        monitor = get_eye_monitor(monitor_key, ear_thresh)

        while True:
            raw_text = await websocket.receive_text()
            msg = json.loads(raw_text)
            if msg.get("type") == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
                continue

            if "ear_threshold" in msg and msg["ear_threshold"] is not None:
                ear_thresh = max(0.14, min(0.28, float(msg["ear_threshold"])))
                monitor.set_ear_threshold(ear_thresh)

            frame = decode_base64_frame(msg.get("image_base64", ""))
            obs = analyzer.analyze_frame(frame, ear_threshold=ear_thresh, baseline_ear=baseline_ear)
            eye_state = monitor.update(obs)

            recorded_alert = None
            emergency_response = None
            if eye_state.newly_triggered_level and eye_state.newly_triggered_event_type:
                saved = record_eye_closure_alert(
                    db=db,
                    user_id=user.id,
                    session_id=session_id,
                    event_type=eye_state.newly_triggered_event_type,
                    alert_level=eye_state.newly_triggered_level,
                    duration_sec=eye_state.continuous_closure_seconds,
                    message=eye_state.warning_message or "",
                    tracking_quality=obs.tracking_confidence,
                )
                recorded_alert = {
                    "id": saved.id,
                    "event_type": saved.event_type,
                    "alert_level": saved.alert_level,
                    "eye_closure_duration": saved.eye_closure_duration,
                    "message": saved.message,
                    "tracking_quality": saved.tracking_quality,
                    "created_at": saved.created_at.isoformat(),
                }
                if eye_state.newly_triggered_level == "CRITICAL":
                    emergency_response = trigger_emergency_response(
                        db=db,
                        user=user,
                        session_id=session_id,
                        eye_closure_duration=eye_state.continuous_closure_seconds,
                        trigger_source="EYE_CLOSURE_10S",
                    )

            eye_dict = eye_state.to_dict()
            face_dict = {
                "face_detected": obs.face_detected,
                "eye_landmarks_available": obs.eye_landmarks_available,
                "tracking_confidence": obs.tracking_confidence,
                "lighting_quality": obs.lighting_quality,
                "head_yaw": obs.head_yaw,
                "head_pitch": obs.head_pitch,
                "head_roll": obs.head_roll,
                "regions_tracked": list(obs.region_landmarks.keys()) if obs.region_landmarks else [],
            }
            _latest_eye_status[user.id] = eye_dict
            _latest_face_status[user.id] = face_dict

            await websocket.send_json(
                {
                    "type": "eye_telemetry",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "observation": obs.to_dict(),
                    "eye_monitoring": eye_dict,
                    "recorded_alert": recorded_alert,
                    "emergency_response": emergency_response,
                }
            )
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        try:
            await websocket.send_json({"type": "error", "message": str(exc)})
        except Exception:
            pass
    finally:
        db.close()
