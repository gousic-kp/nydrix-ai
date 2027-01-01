"""Tests for Real-Time Eye Tracking, 8-Region Face Monitoring, and 2s/5s/10s Continuous Eye-Closure Alerts."""

import base64
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = f"sqlite:///{(BACKEND_DIR / 'test_eye_nydrix.db').as_posix()}"

from app.ai.eye_closure_engine import (
    ATTENTION_MSG,
    CRITICAL_MSG,
    EyeClosureMonitor,
    WARNING_MSG,
)
from app.cv.face_landmarker import FrameObservation, get_vision_analyzer
from app.db.database import Base, engine
from app.main import app


def _make_obs(
    *,
    face_detected: bool = True,
    eye_landmarks_available: bool = True,
    is_reliable: bool = True,
    camera_connected: bool = True,
    left_ear: float = 0.29,
    right_ear: float = 0.29,
    lighting_quality: str = "GOOD",
) -> FrameObservation:
    mean_ear = (left_ear + right_ear) / 2.0
    return FrameObservation(
        timestamp_ms=1000,
        camera_connected=camera_connected,
        model_available=True,
        face_detected=face_detected,
        eye_landmarks_available=eye_landmarks_available,
        tracking_active=face_detected,
        is_reliable=is_reliable,
        unreliable_reason=None if is_reliable else "Unavailable",
        lighting_quality=lighting_quality,
        lighting_score=0.9 if lighting_quality == "GOOD" else 0.1,
        tracking_confidence=0.92 if is_reliable else 0.0,
        left_ear=left_ear,
        right_ear=right_ear,
        mean_ear=mean_ear,
        left_eye_openness=95.0 if left_ear > 0.25 else 5.0,
        right_eye_openness=95.0 if right_ear > 0.25 else 5.0,
        is_eye_closed=left_ear < 0.21 and right_ear < 0.21,
        left_eye_closed=left_ear < 0.21,
        right_eye_closed=right_ear < 0.21,
        gaze_x=0.0,
        gaze_y=0.0,
        head_yaw=0.0,
        head_pitch=0.0,
        head_roll=0.0,
        attention_zone="FORWARD",
        facial_activity=0.05,
    )


@pytest.fixture(scope="module", autouse=True)
def setup_eye_db():
    db_file = BACKEND_DIR / "test_eye_nydrix.db"
    if db_file.exists():
        db_file.unlink()
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()
    if db_file.exists():
        db_file.unlink()


def test_open_eyes_and_normal_blinking_no_false_alert():
    mon = EyeClosureMonitor(ear_threshold=0.21)
    open_obs = _make_obs(left_ear=0.30, right_ear=0.29)
    closed_obs = _make_obs(left_ear=0.14, right_ear=0.15)

    # Normal open tracking
    st = mon.update(open_obs, now_ts=10.0)
    assert st.eye_state == "OPEN"
    assert st.warning_level == "NORMAL"
    assert st.continuous_closure_seconds == 0.0

    # 3 separate normal blinks (0.2s each) over 12 seconds must NEVER accumulate to 2s/5s/10s alerts
    for t in [12.0, 16.0, 20.0]:
        s_blink = mon.update(closed_obs, now_ts=t)
        assert s_blink.eye_state == "BLINKING"
        s_mid = mon.update(closed_obs, now_ts=t + 0.2)
        assert s_mid.newly_triggered_level is None
        s_open = mon.update(open_obs, now_ts=t + 0.25)
        assert s_open.eye_state == "OPEN"
        assert s_open.continuous_closure_seconds == 0.0
        assert s_open.warning_level == "NORMAL"

    assert s_open.blink_count == 3


def test_escalating_2s_5s_10s_continuous_closure_and_recovery():
    mon = EyeClosureMonitor(ear_threshold=0.21)
    open_obs = _make_obs(left_ear=0.30, right_ear=0.30)
    closed_obs = _make_obs(left_ear=0.13, right_ear=0.14)

    mon.update(open_obs, now_ts=100.0)
    s0 = mon.update(closed_obs, now_ts=100.5)
    assert s0.newly_triggered_level is None

    # 2.0s -> ATTENTION
    s2 = mon.update(closed_obs, now_ts=102.6)
    assert s2.warning_level == "ATTENTION"
    assert s2.warning_color == "yellow"
    assert s2.newly_triggered_level == "ATTENTION"
    assert s2.warning_message == ATTENTION_MSG

    # Repeating tick at 3.5s does NOT re-emit ATTENTION
    s3 = mon.update(closed_obs, now_ts=104.0)
    assert s3.warning_level == "ATTENTION"
    assert s3.newly_triggered_level is None

    # 5.0s -> WARNING
    s5 = mon.update(closed_obs, now_ts=105.6)
    assert s5.warning_level == "WARNING"
    assert s5.warning_color == "orange"
    assert s5.newly_triggered_level == "WARNING"
    assert s5.warning_message == WARNING_MSG

    # 10.0s -> CRITICAL
    s10 = mon.update(closed_obs, now_ts=110.6)
    assert s10.warning_level == "CRITICAL"
    assert s10.warning_color == "red"
    assert s10.newly_triggered_level == "CRITICAL"
    assert s10.newly_triggered_event_type == "CRITICAL_10S"
    assert s10.warning_message == CRITICAL_MSG

    # Eyes reopen -> resets timer immediately, and allows retrigger on future event
    s_rec = mon.update(open_obs, now_ts=112.0)
    assert s_rec.eye_state == "OPEN"
    assert s_rec.continuous_closure_seconds == 0.0
    assert s_rec.warning_level == "NORMAL"


def test_reopen_before_10s_resets_timer():
    mon = EyeClosureMonitor(ear_threshold=0.21)
    open_obs = _make_obs(left_ear=0.30, right_ear=0.30)
    closed_obs = _make_obs(left_ear=0.14, right_ear=0.14)

    mon.update(open_obs, now_ts=1.0)
    mon.update(closed_obs, now_ts=2.0)
    s7 = mon.update(closed_obs, now_ts=9.5)  # 7.5s closed -> WARNING, not CRITICAL
    assert s7.warning_level == "WARNING"

    s_reopen = mon.update(open_obs, now_ts=9.7)
    assert s_reopen.continuous_closure_seconds == 0.0
    assert s_reopen.warning_level == "NORMAL"

    # Re-closing for 4s should NOT reach 10s (7.5 + 4 != 11.5)
    mon.update(closed_obs, now_ts=10.0)
    s_new = mon.update(closed_obs, now_ts=14.0)
    assert s_new.continuous_closure_seconds == pytest.approx(4.0, abs=0.05)
    assert s_new.warning_level == "ATTENTION"


def test_missing_face_poor_lighting_and_unavailable_eyes_never_trigger_false_closure():
    mon = EyeClosureMonitor(ear_threshold=0.21)
    open_obs = _make_obs(left_ear=0.30, right_ear=0.30)
    closed_obs = _make_obs(left_ear=0.14, right_ear=0.14)
    no_face_obs = _make_obs(face_detected=False, eye_landmarks_available=False, is_reliable=False)
    no_eyes_obs = _make_obs(face_detected=True, eye_landmarks_available=False, is_reliable=False)
    dark_obs = _make_obs(face_detected=False, eye_landmarks_available=False, is_reliable=False, lighting_quality="TOO_DARK")

    mon.update(open_obs, now_ts=10.0)
    mon.update(closed_obs, now_ts=11.0)
    mon.update(closed_obs, now_ts=12.0)  # 1.0s closed

    # Face disappears for 15 seconds -> timer MUST stay paused at 1.0s and NEVER trigger 10s critical!
    s_nf = mon.update(no_face_obs, now_ts=27.0)
    assert s_nf.eye_state == "UNCERTAIN"
    assert s_nf.timer_paused is True
    assert s_nf.tracking_available is False
    assert s_nf.continuous_closure_seconds == pytest.approx(1.0, abs=0.05)
    assert s_nf.newly_triggered_level is None
    assert "Face not detected" in s_nf.status_message

    # Eye landmarks unavailable
    s_ne = mon.update(no_eyes_obs, now_ts=30.0)
    assert s_ne.eye_state == "UNCERTAIN"
    assert s_ne.timer_paused is True
    assert "Eye tracking unavailable" in s_ne.status_message

    # Poor lighting
    s_dark = mon.update(dark_obs, now_ts=35.0)
    assert s_dark.timer_paused is True
    assert s_dark.newly_triggered_level is None

    # Camera disconnects -> analyzer returns camera_connected=False, is_reliable=False
    analyzer = get_vision_analyzer()
    dc_obs = analyzer.analyze_frame(None)
    assert dc_obs.camera_connected is False
    assert dc_obs.is_reliable is False


def test_eye_monitoring_rest_and_websocket_endpoints():
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "driver@nydrix.ai", "password": "Nydrix@2026"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        start = client.post("/api/monitoring/start", headers=headers, json={"ear_threshold": 0.21})
        assert start.status_code == 200
        sid = start.json()["session_id"]

        # WebSocket /ws/eye-monitoring handles frame & returns eye_monitoring state
        blank = np.zeros((120, 160, 3), dtype=np.uint8)
        _, buf = cv2.imencode(".jpg", blank)
        b64 = base64.b64encode(buf).decode("utf-8")

        with client.websocket_connect(f"/ws/eye-monitoring?token={token}&session_id={sid}") as ws:
            ws.send_json({"type": "frame", "image_base64": b64})
            reply = ws.receive_json()
            assert reply["type"] == "eye_telemetry"
            assert reply["eye_monitoring"]["eye_state"] == "UNCERTAIN"
            assert reply["eye_monitoring"]["tracking_available"] is False

        eye_status = client.get("/api/monitoring/eye-status", headers=headers)
        assert eye_status.status_code == 200
        assert eye_status.json()["eye_state"] == "UNCERTAIN"

        face_status = client.get("/api/monitoring/face-status", headers=headers)
        assert face_status.status_code == 200
        assert face_status.json()["face_detected"] is False

        alerts_res = client.get("/api/monitoring/alerts", headers=headers)
        assert alerts_res.status_code == 200

        stop = client.post("/api/monitoring/stop", headers=headers, json={"session_id": sid})
        assert stop.status_code == 200
        assert stop.json()["status"] == "COMPLETED"


def test_eye_closure_alert_persistence_and_acknowledgement():
    from app.db.database import SessionLocal
    from app.db.models import User
    from app.routes.eye_monitoring import record_eye_closure_alert

    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "driver@nydrix.ai", "password": "Nydrix@2026"},
        )
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        db = SessionLocal()
        try:
            user = db.query(User).filter(User.email == "driver@nydrix.ai").first()
            saved = record_eye_closure_alert(
                db=db,
                user_id=user.id,
                session_id=None,
                event_type="CRITICAL_10S",
                alert_level="CRITICAL",
                duration_sec=10.2,
                message=CRITICAL_MSG,
                tracking_quality=0.91,
            )
            saved_id = saved.id
        finally:
            db.close()

        list_res = client.get("/api/monitoring/alerts", headers=headers)
        assert list_res.status_code == 200
        found = next((a for a in list_res.json()["alerts"] if a["id"] == saved_id), None)
        assert found is not None
        assert found["alert_level"] == "CRITICAL"
        assert found["is_acknowledged"] is False

        ack = client.post("/api/monitoring/alerts/acknowledge", headers=headers, json={"alert_id": saved_id})
        assert ack.status_code == 200
        assert ack.json()["is_acknowledged"] is True


def test_anatomical_left_right_eye_landmark_indices():
    from mediapipe.tasks.python.vision import FaceLandmarksConnections as F
    from app.cv.face_landmarker import (
        LEFT_BROW_IDX,
        LEFT_EYE_IDX,
        LEFT_IRIS_IDX,
        RIGHT_BROW_IDX,
        RIGHT_EYE_IDX,
        RIGHT_IRIS_IDX,
    )

    mp_left_eye = {c.start for c in F.FACE_LANDMARKS_LEFT_EYE} | {c.end for c in F.FACE_LANDMARKS_LEFT_EYE}
    mp_right_eye = {c.start for c in F.FACE_LANDMARKS_RIGHT_EYE} | {c.end for c in F.FACE_LANDMARKS_RIGHT_EYE}
    mp_left_brow = {c.start for c in F.FACE_LANDMARKS_LEFT_EYEBROW} | {c.end for c in F.FACE_LANDMARKS_LEFT_EYEBROW}
    mp_right_brow = {c.start for c in F.FACE_LANDMARKS_RIGHT_EYEBROW} | {c.end for c in F.FACE_LANDMARKS_RIGHT_EYEBROW}
    mp_left_iris = {c.start for c in F.FACE_LANDMARKS_LEFT_IRIS} | {c.end for c in F.FACE_LANDMARKS_LEFT_IRIS}
    mp_right_iris = {c.start for c in F.FACE_LANDMARKS_RIGHT_IRIS} | {c.end for c in F.FACE_LANDMARKS_RIGHT_IRIS}

    assert set(LEFT_EYE_IDX).issubset(mp_left_eye)
    assert set(RIGHT_EYE_IDX).issubset(mp_right_eye)
    assert set(LEFT_BROW_IDX).issubset(mp_left_brow)
    assert set(RIGHT_BROW_IDX).issubset(mp_right_brow)
    assert mp_left_iris.issubset(set(LEFT_IRIS_IDX))
    assert mp_right_iris.issubset(set(RIGHT_IRIS_IDX))
