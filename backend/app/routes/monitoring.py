"""Live Driver Monitoring REST + WebSocket endpoints with OpenCV + MediaPipe FaceLandmarker."""

from datetime import datetime, timezone
import json
import time
from typing import Any, Dict, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.ai.alert_engine import get_alert_manager
from app.ai.baseline_engine import compare_against_baseline
from app.ai.environmental_engine import compute_environmental_risk
from app.ai.fatigue_engine import estimate_fatigue
from app.ai.workload_engine import get_workload_engine
from app.core.deps import get_current_user, get_user_from_token_str
from app.cv.face_landmarker import decode_base64_frame, get_vision_analyzer
from app.cv.feature_extractor import SessionFeatureExtractor
from app.db.database import SessionLocal, get_db
from app.db.models import (
    AttentionMetric,
    CognitiveEvent,
    CognitiveMetric,
    DriverBaseline,
    DriverProfile,
    EnvironmentalCondition,
    FatigueMetric,
    MonitoringSession,
    Notification,
    PrivacyPreference,
    Recommendation,
    User,
    UserSetting,
)
from app.schemas.monitoring import FrameAnalysisRequest, SessionStartRequest, SessionStopRequest
from app.routes.eye_monitoring import (
    _latest_eye_status,
    _latest_face_status,
    get_eye_monitor,
    record_eye_closure_alert,
    resolve_user_ear_threshold,
)
from app.services.emergency_service import trigger_emergency_response

router = APIRouter(prefix="/api/v1/monitoring", tags=["Live Monitoring"])

# In-memory feature extractors keyed by session_id
_session_extractors: Dict[int, SessionFeatureExtractor] = {}
_last_persist_ts: Dict[int, float] = {}
_last_classification: Dict[int, str] = {}
_last_zone_logged: Dict[int, str] = {}


def _get_extractor(session_id: int) -> SessionFeatureExtractor:
    if session_id not in _session_extractors:
        _session_extractors[session_id] = SessionFeatureExtractor(window_seconds=20.0)
    return _session_extractors[session_id]


def _process_observation_pipeline(
    db: Session,
    user: User,
    session: Optional[MonitoringSession],
    image_base64: str,
    env_ctx: Optional[Dict[str, Any]] = None,
    persist_interval_sec: float = 2.0,
    ear_threshold_override: Optional[float] = None,
) -> Dict[str, Any]:
    analyzer = get_vision_analyzer()
    frame = decode_base64_frame(image_base64)
    ts_ms = int(time.time() * 1000)
    ear_thresh, baseline_ear = resolve_user_ear_threshold(db, user.id, ear_threshold_override)
    obs = analyzer.analyze_frame(frame, timestamp_ms=ts_ms, ear_threshold=ear_thresh, baseline_ear=baseline_ear)

    eye_key = session.id if session else -user.id
    eye_monitor = get_eye_monitor(eye_key, ear_thresh)
    eye_state = eye_monitor.update(obs)
    recorded_eye_alert = None
    emergency_response = None
    if eye_state.newly_triggered_level and eye_state.newly_triggered_event_type:
        saved_ec = record_eye_closure_alert(
            db=db,
            user_id=user.id,
            session_id=session.id if session else None,
            event_type=eye_state.newly_triggered_event_type,
            alert_level=eye_state.newly_triggered_level,
            duration_sec=eye_state.continuous_closure_seconds,
            message=eye_state.warning_message or "",
            tracking_quality=obs.tracking_confidence,
        )
        recorded_eye_alert = {
            "id": saved_ec.id,
            "event_type": saved_ec.event_type,
            "alert_level": saved_ec.alert_level,
            "eye_closure_duration": saved_ec.eye_closure_duration,
            "message": saved_ec.message,
            "tracking_quality": saved_ec.tracking_quality,
            "is_acknowledged": saved_ec.is_acknowledged,
            "created_at": saved_ec.created_at.isoformat(),
        }
        if eye_state.newly_triggered_level == "CRITICAL":
            emergency_response = trigger_emergency_response(
                db=db,
                user=user,
                session_id=session.id if session else None,
                eye_closure_duration=eye_state.continuous_closure_seconds,
                trigger_source="EYE_CLOSURE_10S",
            )

    eye_dict = eye_state.to_dict()
    _latest_eye_status[user.id] = eye_dict
    _latest_face_status[user.id] = {
        "face_detected": obs.face_detected,
        "eye_landmarks_available": obs.eye_landmarks_available,
        "tracking_confidence": obs.tracking_confidence,
        "lighting_quality": obs.lighting_quality,
        "head_yaw": obs.head_yaw,
        "head_pitch": obs.head_pitch,
        "head_roll": obs.head_roll,
        "regions_tracked": list(obs.region_landmarks.keys()) if obs.region_landmarks else [],
    }

    extractor = _get_extractor(session.id if session else -user.id)
    features = extractor.push(obs)

    baseline = (
        db.query(DriverBaseline)
        .filter(DriverBaseline.user_id == user.id, DriverBaseline.is_active == True)
        .order_by(DriverBaseline.calibrated_at.desc())
        .first()
    )
    user_settings = db.query(UserSetting).filter(UserSetting.user_id == user.id).first()
    sensitivity = user_settings.alert_sensitivity if user_settings else "balanced"

    env_data = compute_environmental_risk(
        traffic_status=(env_ctx or {}).get("traffic_status", "Moderate"),
        weather_status=(env_ctx or {}).get("weather_status", "Clear"),
        visibility_status=(env_ctx or {}).get("visibility_status", "Good"),
        road_complexity=(env_ctx or {}).get("road_complexity", "Standard Highway"),
        journey_duration_minutes=(env_ctx or {}).get("journey_duration_minutes", 5.0),
        navigation_complexity=float((env_ctx or {}).get("navigation_complexity", 0.25)),
    )

    elapsed_min = 0.0
    if session and session.started_at:
        started = session.started_at.replace(tzinfo=timezone.utc) if session.started_at.tzinfo is None else session.started_at
        elapsed_min = max(0.0, (datetime.now(timezone.utc) - started).total_seconds() / 60.0)

    delta = compare_against_baseline(features, baseline)
    workload = get_workload_engine().estimate(
        obs=obs,
        features=features,
        delta=delta,
        environmental_complexity=env_data["complexity_score"],
        session_duration_minutes=elapsed_min,
    )
    fatigue = estimate_fatigue(obs=obs, features=features, baseline=baseline)

    triggered_alert = None
    now_sec = time.time()

    if session and session.status == "ACTIVE" and workload.is_reliable:
        last_t = _last_persist_ts.get(session.id, 0.0)
        if now_sec - last_t >= persist_interval_sec:
            _last_persist_ts[session.id] = now_sec
            privacy = db.query(PrivacyPreference).filter(PrivacyPreference.user_id == user.id).first()
            should_store = privacy.store_session_metrics if privacy else True

            if should_store:
                db.add(
                    CognitiveMetric(
                        session_id=session.id,
                        workload_score=workload.workload_score,
                        classification=workload.classification,
                        confidence=workload.confidence,
                        signal_quality=workload.signal_quality,
                        is_reliable=True,
                        blink_frequency=features.blink_frequency_bpm,
                        eye_closure_ratio=features.eye_closure_ratio,
                        gaze_change_rate=features.gaze_change_rate,
                        head_movement_rate=features.head_movement_rate,
                        facial_movement_index=features.facial_movement_index,
                        environmental_complexity=env_data["complexity_score"],
                        contributing_indicators=workload.contributing_indicators,
                    )
                )
                db.add(
                    AttentionMetric(
                        session_id=session.id,
                        attention_score=features.attention_consistency,
                        attention_zone=obs.attention_zone if obs.attention_zone != "UNKNOWN" else "FORWARD",
                        gaze_x=obs.gaze_x,
                        gaze_y=obs.gaze_y,
                        head_yaw=obs.head_yaw,
                        head_pitch=obs.head_pitch,
                        head_roll=obs.head_roll,
                        consistency_score=features.attention_consistency,
                    )
                )
                db.add(
                    FatigueMetric(
                        session_id=session.id,
                        fatigue_score=fatigue.fatigue_score,
                        fatigue_level=fatigue.fatigue_level,
                        perclos=fatigue.perclos,
                        eye_aspect_ratio=fatigue.eye_aspect_ratio,
                        eye_closure_duration_ms=fatigue.eye_closure_duration_ms,
                        prolonged_closure_event=fatigue.prolonged_closure_event,
                        blink_rate_bpm=fatigue.blink_rate_bpm,
                        head_nod_detected=fatigue.head_nod_detected,
                    )
                )

                # Cognitive Event Transitions
                prev_cls = _last_classification.get(session.id)
                if prev_cls and prev_cls != workload.classification:
                    if workload.classification == "HIGH" or (prev_cls == "LOW" and workload.classification == "MODERATE"):
                        db.add(
                            CognitiveEvent(
                                session_id=session.id,
                                event_type="WORKLOAD_INCREASED",
                                title=f"Workload Shifted to {workload.classification}",
                                explanation=workload.explanation,
                                metrics_snapshot={
                                    "workload": workload.workload_score,
                                    "attention": features.attention_consistency,
                                },
                            )
                        )
                    elif prev_cls in ("HIGH", "MODERATE") and workload.classification == "LOW":
                        db.add(
                            CognitiveEvent(
                                session_id=session.id,
                                event_type="WORKLOAD_REDUCED",
                                title="Workload Returned to LOW",
                                explanation="Behavioural indicators stabilized near baseline.",
                                metrics_snapshot={"workload": workload.workload_score},
                            )
                        )
                _last_classification[session.id] = workload.classification

                prev_zone = _last_zone_logged.get(session.id)
                if prev_zone and prev_zone != obs.attention_zone and obs.attention_zone != "FORWARD":
                    db.add(
                        CognitiveEvent(
                            session_id=session.id,
                            event_type="ATTENTION_CHANGED",
                            title=f"Estimated Gaze Shifted {obs.attention_zone}",
                            explanation=f"Estimated visual gaze/head direction moved to {obs.attention_zone}.",
                            metrics_snapshot={"zone": obs.attention_zone, "yaw": obs.head_yaw, "pitch": obs.head_pitch},
                        )
                    )
                _last_zone_logged[session.id] = obs.attention_zone

                alert_obj = get_alert_manager().evaluate_and_record(
                    db=db,
                    session_id=session.id,
                    user_id=user.id,
                    workload_score=workload.workload_score,
                    fatigue_score=fatigue.fatigue_score,
                    prolonged_closure=fatigue.prolonged_closure_event,
                    attention_score=features.attention_consistency,
                    is_reliable=True,
                    sensitivity=sensitivity,
                )
                if alert_obj:
                    session.alert_count = (session.alert_count or 0) + 1
                    db.add(
                        CognitiveEvent(
                            session_id=session.id,
                            event_type="ALERT_GENERATED",
                            title=alert_obj.title,
                            explanation=alert_obj.explanation or alert_obj.message,
                            metrics_snapshot={"level": alert_obj.level, "workload": workload.workload_score},
                        )
                    )
                    triggered_alert = {
                        "id": alert_obj.id,
                        "level": alert_obj.level,
                        "category": alert_obj.category,
                        "title": alert_obj.title,
                        "message": alert_obj.message,
                        "explanation": alert_obj.explanation,
                    }
                db.commit()

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "session_id": session.id if session else None,
        "observation": obs.to_dict(),
        "features": features.to_dict(),
        "workload": workload.to_dict(),
        "fatigue": fatigue.to_dict(),
        "environmental": env_data,
        "triggered_alert": triggered_alert,
        "eye_monitoring": eye_dict,
        "recorded_eye_alert": recorded_eye_alert,
        "emergency_response": emergency_response,
        "focus_mode_recommended": bool(
            workload.is_reliable
            and user_settings
            and user_settings.auto_focus_mode
            and workload.workload_score >= user_settings.focus_mode_threshold
        ),
    }


@router.post("/sessions/start")
def start_session(
    payload: SessionStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Close any stale active sessions for this user
    active_sessions = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.user_id == current_user.id, MonitoringSession.status == "ACTIVE")
        .all()
    )
    for stale in active_sessions:
        stale.status = "COMPLETED"
        stale.ended_at = datetime.now(timezone.utc)

    is_sim = payload.session_type == "SCENARIO_SIM"
    code_prefix = "SIM" if is_sim else "LIVE"
    sess = MonitoringSession(
        session_code=f"{code_prefix}-{uuid.uuid4().hex[:8].upper()}",
        user_id=current_user.id,
        session_type=payload.session_type,
        scenario_id=payload.scenario_id,
        is_simulated=is_sim,
        status="ACTIVE",
        environmental_summary=f"{payload.weather_status} · {payload.traffic_status} Traffic",
    )
    db.add(sess)
    db.flush()

    env_risk = compute_environmental_risk(
        traffic_status=payload.traffic_status,
        weather_status=payload.weather_status,
        visibility_status=payload.visibility_status,
        road_complexity=payload.road_complexity,
        navigation_complexity=payload.navigation_complexity,
    )
    db.add(
        EnvironmentalCondition(
            session_id=sess.id,
            source_mode="SIMULATED",
            traffic_status=payload.traffic_status,
            weather_status=payload.weather_status,
            visibility_status=payload.visibility_status,
            road_complexity=payload.road_complexity,
            navigation_complexity=payload.navigation_complexity,
            complexity_score=env_risk["complexity_score"],
        )
    )
    db.add(
        CognitiveEvent(
            session_id=sess.id,
            event_type="SESSION_STARTED",
            title=f"{'Simulated' if is_sim else 'Live Webcam'} Monitoring Started",
            explanation=f"Session {sess.session_code} initialized.",
        )
    )
    db.add(
        Notification(
            user_id=current_user.id,
            category="session_update",
            severity="INFO",
            title="Monitoring Session Active",
            message=f"Started session {sess.session_code} ({sess.session_type}).",
        )
    )
    db.commit()
    db.refresh(sess)

    _session_extractors[sess.id] = SessionFeatureExtractor(window_seconds=20.0)
    return {
        "session": {
            "id": sess.id,
            "session_code": sess.session_code,
            "session_type": sess.session_type,
            "is_simulated": sess.is_simulated,
            "status": sess.status,
            "started_at": sess.started_at,
        }
    }


@router.post("/sessions/{session_id}/stop")
def stop_session(
    session_id: int,
    payload: SessionStopRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sess = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.id == session_id, MonitoringSession.user_id == current_user.id)
        .first()
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Monitoring session not found")

    now = datetime.now(timezone.utc)
    started = sess.started_at.replace(tzinfo=timezone.utc) if sess.started_at.tzinfo is None else sess.started_at
    sess.ended_at = now
    sess.duration_seconds = max(1, int((now - started).total_seconds()))
    sess.status = "COMPLETED"
    if payload and payload.summary_notes:
        sess.summary_notes = payload.summary_notes

    cog = db.query(CognitiveMetric).filter(CognitiveMetric.session_id == sess.id, CognitiveMetric.is_reliable == True).all()
    att = db.query(AttentionMetric).filter(AttentionMetric.session_id == sess.id).all()
    fat = db.query(FatigueMetric).filter(FatigueMetric.session_id == sess.id).all()

    if cog:
        sess.avg_workload = round(sum(m.workload_score for m in cog) / len(cog), 1)
        sess.peak_workload = round(max(m.workload_score for m in cog), 1)
        sess.avg_blink_rate = round(sum(m.blink_frequency for m in cog) / len(cog), 1)
        sess.data_quality = round(sum(m.signal_quality for m in cog) / len(cog), 2)
    else:
        sess.data_quality = 0.0

    if att:
        sess.avg_attention_score = round(sum(m.attention_score for m in att) / len(att), 1)
    if fat:
        sess.avg_fatigue_score = round(sum(m.fatigue_score for m in fat) / len(fat), 1)

    # Generate personalized recommendation based on session summary
    if sess.avg_workload is not None:
        if sess.avg_workload >= 65.0:
            db.add(
                Recommendation(
                    session_id=sess.id,
                    user_id=current_user.id,
                    priority="HIGH",
                    category="SAFETY",
                    title="Reduce Concurrent Cabin Demand",
                    action_text="Activate Focus Mode before high-complexity segments and take a 10-minute rest break after prolonged trips.",
                    rationale=f"Session averaged {sess.avg_workload}% estimated workload with peak {sess.peak_workload}%.",
                )
            )
        else:
            db.add(
                Recommendation(
                    session_id=sess.id,
                    user_id=current_user.id,
                    priority="LOW",
                    category="PERFORMANCE",
                    title="Steady Cognitive Profile Maintained",
                    action_text="Keep periodic baseline recalibrations active when lighting or seating posture changes.",
                    rationale=f"Session averaged {sess.avg_workload}% estimated workload.",
                )
            )

    db.add(
        CognitiveEvent(
            session_id=sess.id,
            event_type="SESSION_COMPLETED",
            title="Monitoring Session Completed",
            explanation=f"Saved session {sess.session_code} ({sess.duration_seconds}s).",
            metrics_snapshot={
                "avg_workload": sess.avg_workload,
                "peak_workload": sess.peak_workload,
                "avg_attention_score": sess.avg_attention_score,
            },
        )
    )

    # Update Driver Digital Twin profile using real non-simulated sessions (or all if none)
    profile = db.query(DriverProfile).filter(DriverProfile.user_id == current_user.id).first()
    if profile and not sess.is_simulated:
        live_sessions = (
            db.query(MonitoringSession)
            .filter(
                MonitoringSession.user_id == current_user.id,
                MonitoringSession.is_simulated == False,
                MonitoringSession.status == "COMPLETED",
                MonitoringSession.avg_workload.isnot(None),
            )
            .all()
        )
        if live_sessions:
            profile.total_sessions = len(live_sessions)
            profile.total_monitoring_minutes = round(sum(s.duration_seconds for s in live_sessions) / 60.0, 1)
            profile.avg_estimated_workload = round(sum(s.avg_workload for s in live_sessions) / len(live_sessions), 1)
            att_vals = [s.avg_attention_score for s in live_sessions if s.avg_attention_score is not None]
            if att_vals:
                profile.avg_attention_score = round(sum(att_vals) / len(att_vals), 1)
            blink_vals = [s.avg_blink_rate for s in live_sessions if s.avg_blink_rate is not None]
            if blink_vals:
                profile.typical_blink_rate = round(sum(blink_vals) / len(blink_vals), 1)
            profile.digital_twin_summary = {
                "status": "Updated from live webcam sessions",
                "live_sessions_count": len(live_sessions),
                "data_origin": "LIVE_WEBCAM",
                "last_updated": now.isoformat(),
            }

    db.commit()
    db.refresh(sess)
    _session_extractors.pop(sess.id, None)
    _last_persist_ts.pop(sess.id, None)
    _last_classification.pop(sess.id, None)
    _last_zone_logged.pop(sess.id, None)

    return {
        "session": {
            "id": sess.id,
            "session_code": sess.session_code,
            "status": sess.status,
            "duration_seconds": sess.duration_seconds,
            "avg_workload": sess.avg_workload,
            "peak_workload": sess.peak_workload,
            "avg_attention_score": sess.avg_attention_score,
            "avg_fatigue_score": sess.avg_fatigue_score,
            "alert_count": sess.alert_count,
            "data_quality": sess.data_quality,
        }
    }


@router.post("/analyze-frame")
def analyze_single_frame(
    payload: FrameAnalysisRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sess = None
    if payload.session_id:
        sess = (
            db.query(MonitoringSession)
            .filter(MonitoringSession.id == payload.session_id, MonitoringSession.user_id == current_user.id)
            .first()
        )
    return _process_observation_pipeline(
        db=db,
        user=current_user,
        session=sess,
        image_base64=payload.image_base64,
        env_ctx=payload.environmental_context,
        persist_interval_sec=1.8,
        ear_threshold_override=payload.ear_threshold,
    )


@router.websocket("/ws/monitor/{session_id}")
async def websocket_monitor(
    websocket: WebSocket,
    session_id: int,
    token: str = Query(...),
):
    db = SessionLocal()
    try:
        user = get_user_from_token_str(token, db)
        if not user:
            await websocket.close(code=4001, reason="Unauthorized")
            return

        sess = (
            db.query(MonitoringSession)
            .filter(MonitoringSession.id == session_id, MonitoringSession.user_id == user.id)
            .first()
        )
        if not sess:
            await websocket.close(code=4004, reason="Session not found")
            return

        await websocket.accept()
        while True:
            raw_text = await websocket.receive_text()
            msg = json.loads(raw_text)
            if msg.get("type") == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
                continue

            image_b64 = msg.get("image_base64", "")
            env_ctx = msg.get("environmental_context")
            ear_override = msg.get("ear_threshold")
            result = _process_observation_pipeline(
                db=db,
                user=user,
                session=sess,
                image_base64=image_b64,
                env_ctx=env_ctx,
                persist_interval_sec=1.8,
                ear_threshold_override=float(ear_override) if ear_override is not None else None,
            )
            await websocket.send_json({"type": "telemetry", **result})
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        try:
            await websocket.send_json({"type": "error", "message": str(exc)})
        except Exception:
            pass
    finally:
        db.close()
