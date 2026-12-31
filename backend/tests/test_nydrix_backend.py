"""Comprehensive unit and integration tests for NYDRIX AI backend."""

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

os.environ["DATABASE_URL"] = f"sqlite:///{(BACKEND_DIR / 'test_nydrix.db').as_posix()}"

from app.ai.baseline_engine import compare_against_baseline
from app.ai.fatigue_engine import estimate_fatigue
from app.ai.predictive_engine import analyze_overload_risk
from app.ai.workload_engine import get_workload_engine
from app.cv.face_landmarker import FrameObservation, compute_ear, get_vision_analyzer
from app.cv.feature_extractor import SessionFeatureExtractor
from app.db.database import Base, engine
from app.main import app


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    db_file = BACKEND_DIR / "test_nydrix.db"
    if db_file.exists():
        db_file.unlink()
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()
    if db_file.exists():
        db_file.unlink()


def test_health_and_17_tables_created():
    with TestClient(app) as client:
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        assert res.json()["service"] == "NYDRIX AI"

    table_names = set(Base.metadata.tables.keys())
    expected_17 = {
        "users",
        "driver_profiles",
        "driver_baselines",
        "monitoring_sessions",
        "cognitive_metrics",
        "attention_metrics",
        "fatigue_metrics",
        "environmental_conditions",
        "alerts",
        "cognitive_events",
        "recommendations",
        "scenarios",
        "notifications",
        "user_settings",
        "privacy_preferences",
        "fleet_profiles",
        "audit_logs",
        "eye_closure_alerts",
        "emergency_contacts",
        "driver_locations",
        "location_history",
        "nearby_places",
        "emergency_events",
        "emergency_notifications",
        "parking_recommendations",
        "vehicle_status",
        "hazard_events",
        "emergency_response_logs",
    }
    assert expected_17.issubset(table_names)
    assert len(table_names) == 28


def test_cv_ear_and_unreliable_blank_frame():
    pts = np.array([[0, 0], [1, 2], [3, 2], [4, 0], [3, -2], [1, -2]], dtype=np.float64)
    ear = compute_ear(pts)
    assert 0.9 < ear < 1.1

    dark = np.zeros((240, 320, 3), dtype=np.uint8)
    analyzer = get_vision_analyzer()
    obs = analyzer.analyze_frame(dark, timestamp_ms=100)
    assert obs.face_detected is False
    assert obs.is_reliable is False
    assert obs.lighting_quality == "TOO_DARK"

    # Workload engine must mark output UNRELIABLE when face is missing
    extractor = SessionFeatureExtractor()
    feats = extractor.push(obs, now_ts=100.0)
    delta = compare_against_baseline(feats, None)
    est = get_workload_engine().estimate(obs, feats, delta, 30.0, 2.0)
    assert est.is_reliable is False
    assert est.classification == "UNRELIABLE"


def test_workload_fatigue_and_predictive_engines():
    obs = FrameObservation(
        timestamp_ms=1000,
        camera_connected=True,
        model_available=True,
        face_detected=True,
        eye_landmarks_available=True,
        tracking_active=True,
        is_reliable=True,
        unreliable_reason=None,
        lighting_quality="GOOD",
        lighting_score=0.9,
        tracking_confidence=0.92,
        left_ear=0.28,
        right_ear=0.29,
        mean_ear=0.285,
        left_eye_openness=92.0,
        right_eye_openness=94.0,
        is_eye_closed=False,
        left_eye_closed=False,
        right_eye_closed=False,
        gaze_x=0.05,
        gaze_y=0.02,
        head_yaw=2.0,
        head_pitch=-1.5,
        head_roll=0.5,
        attention_zone="FORWARD",
        facial_activity=0.08,
    )
    extractor = SessionFeatureExtractor()
    feats = extractor.push(obs, now_ts=1000.0)
    delta = compare_against_baseline(feats, None)
    w = get_workload_engine().estimate(obs, feats, delta, 20.0, 5.0)
    assert w.is_reliable is True
    assert 0.0 <= w.workload_score <= 100.0
    assert w.classification in {"LOW", "MODERATE", "HIGH"}

    f = estimate_fatigue(obs, feats, None)
    assert f.fatigue_level in {"NORMAL", "MILD", "ELEVATED"}

    insufficient = analyze_overload_risk([30.0, 35.0], [90.0, 88.0])
    assert insufficient["sufficient_data"] is False

    rising = analyze_overload_risk([35.0, 44.0, 55.0, 66.0, 74.0, 81.0], [85.0, 80.0, 72.0, 65.0, 58.0, 54.0])
    assert rising["sufficient_data"] is True
    assert rising["trend_direction"] == "RISING"
    assert rising["risk_category"] in {"ELEVATED", "HIGH"}


def test_auth_monitoring_sessions_scenarios_companion_pdf_and_rbac():
    with TestClient(app) as client:
        # Protected route rejects unauthenticated calls
        assert client.get("/api/v1/sessions").status_code == 401

        # Register new user
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Test Driver",
                "email": "testdriver@nydrix.ai",
                "password": "StrongPassword123!",
                "confirm_password": "StrongPassword123!",
                "vehicle_type": "EV Coupe",
            },
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Companion gracefully explains missing data for brand-new user
        comp_empty = client.post(
            "/api/v1/companion/ask",
            headers=headers,
            json={"question": "What is my current cognitive load?"},
        )
        assert comp_empty.status_code == 200
        assert comp_empty.json()["data_available"] is False

        # Save calibration baseline
        cal = client.post(
            "/api/v1/baseline/save",
            headers=headers,
            json={
                "baseline_ear": 0.29,
                "baseline_blink_rate": 15.5,
                "baseline_head_movement": 0.11,
                "baseline_gaze_variance": 0.06,
                "baseline_facial_movement": 0.05,
                "calibration_quality": 0.89,
                "sample_count": 30,
            },
        )
        assert cal.status_code == 200

        # Start and analyze blank frame (verifies no crash and unreliable reporting)
        start_res = client.post(
            "/api/v1/monitoring/sessions/start",
            headers=headers,
            json={"session_type": "LIVE_WEBCAM"},
        )
        assert start_res.status_code == 200
        sess_id = start_res.json()["session"]["id"]

        blank = np.zeros((120, 160, 3), dtype=np.uint8)
        _, buf = cv2.imencode(".jpg", blank)
        b64 = base64.b64encode(buf).decode("utf-8")
        frame_res = client.post(
            "/api/v1/monitoring/analyze-frame",
            headers=headers,
            json={"image_base64": b64, "session_id": sess_id},
        )
        assert frame_res.status_code == 200
        assert frame_res.json()["workload"]["is_reliable"] is False

        stop_res = client.post(f"/api/v1/monitoring/sessions/{sess_id}/stop", headers=headers)
        assert stop_res.status_code == 200
        assert stop_res.json()["session"]["status"] == "COMPLETED"

        # Export PDF Report
        pdf_res = client.get(f"/api/v1/sessions/{sess_id}/report.pdf", headers=headers)
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF")

        # 9 Scenarios seeded and isolated simulation tick
        sc_res = client.get("/api/v1/scenarios", headers=headers)
        assert sc_res.status_code == 200
        scenarios = sc_res.json()["scenarios"]
        assert len(scenarios) == 9

        tick = client.post(
            "/api/v1/scenarios/simulate-tick",
            headers=headers,
            json={"scenario_id": scenarios[0]["id"], "elapsed_seconds": 10, "step_index": 3},
        )
        assert tick.status_code == 200
        assert tick.json()["is_simulated"] is True
        assert tick.json()["label"] == "SIMULATED"

        # Driver cannot access Fleet Intelligence (RBAC 403)
        assert client.get("/api/v1/fleet/overview", headers=headers).status_code == 403

        # Fleet admin CAN access Fleet Intelligence
        admin_login = client.post(
            "/api/v1/auth/login",
            json={"email": "fleet@nydrix.ai", "password": "FleetAdmin@2026"},
        )
        assert admin_login.status_code == 200
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
        fleet_res = client.get("/api/v1/fleet/overview", headers=admin_headers)
        assert fleet_res.status_code == 200
        assert fleet_res.json()["aggregates"]["registered_drivers"] >= 2

        # Password reset flow
        fp = client.post("/api/v1/auth/forgot-password", json={"email": "testdriver@nydrix.ai"})
        assert fp.status_code == 200
        reset_code = fp.json()["dev_reset_token"]
        rp = client.post(
            "/api/v1/auth/reset-password",
            json={
                "email": "testdriver@nydrix.ai",
                "reset_token": reset_code,
                "new_password": "NewStrongPassword123!",
            },
        )
        assert rp.status_code == 200
        relogin = client.post(
            "/api/v1/auth/login",
            json={"email": "testdriver@nydrix.ai", "password": "NewStrongPassword123!"},
        )
        assert relogin.status_code == 200
