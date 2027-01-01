"""Tests for dataset generation, RandomForest ML endpoints, workload ML inference, and day/night theme settings."""

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = f"sqlite:///{(BACKEND_DIR / 'test_nydrix.db').as_posix()}"

from app.ai.baseline_engine import compare_against_baseline
from app.ai.dataset_engine import CLASSES, FEATURE_COLUMNS, DatasetModelEngine
from app.ai.workload_engine import get_workload_engine
from app.cv.face_landmarker import FrameObservation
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


def _register_and_headers(client: TestClient, email: str = "ml_driver@nydrix.ai"):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "ML Test Driver",
            "email": email,
            "password": "Password123!",
            "confirm_password": "Password123!",
            "vehicle_type": "Electric Sedan",
        },
    )
    if res.status_code == 400:
        res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    assert res.status_code in (200, 201), res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_dataset_engine_isolated_benchmark_and_predict(tmp_path):
    csv_path = tmp_path / "isolated_dataset.csv"
    ds = DatasetModelEngine(path=csv_path)
    ov = ds.overview(preview_limit=10)
    assert ov["total_rows"] == 360
    assert ov["class_distribution"] == {"LOW": 120, "MODERATE": 120, "HIGH": 120}
    assert ov["evaluation"]["accuracy"] >= 0.85
    assert len(ov["evaluation"]["feature_importances"]) == len(FEATURE_COLUMNS)

    pred = ds.predict_probabilities(
        {
            "blink_frequency_bpm": 10.0,
            "mean_ear": 0.21,
            "eye_closure_ratio": 0.24,
            "eye_closure_duration_ms": 600.0,
            "gaze_change_rate": 0.70,
            "gaze_variance": 0.18,
            "head_movement_rate": 0.45,
            "facial_movement_index": 0.22,
            "attention_consistency": 48.0,
            "environmental_complexity": 82.0,
            "session_duration_min": 90.0,
        }
    )
    assert pred is not None
    assert pred["predicted_class"] in CLASSES
    assert abs(sum(pred["probabilities"].values()) - 1.0) <= 0.05

    res = ds.append_rows(
        [
            {
                **{col: 15.0 for col in FEATURE_COLUMNS},
                "workload_label": "LOW",
                "scenario": "Test Added Row",
            }
        ]
    )
    assert res["added_rows"] == 1
    assert res["total_rows"] == 361


def test_workload_engine_exposes_ml_prediction():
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
        tracking_confidence=0.95,
        left_ear=0.22,
        right_ear=0.23,
        mean_ear=0.225,
        left_eye_openness=65.0,
        right_eye_openness=68.0,
        is_eye_closed=False,
        left_eye_closed=False,
        right_eye_closed=False,
        gaze_x=0.18,
        gaze_y=0.05,
        head_yaw=6.0,
        head_pitch=-3.0,
        head_roll=1.0,
        attention_zone="FORWARD",
        facial_activity=0.16,
    )
    extractor = SessionFeatureExtractor()
    feats = extractor.push(obs, now_ts=1000.0)
    delta = compare_against_baseline(feats, None)
    wl_engine = get_workload_engine()
    estimate = wl_engine.estimate(obs, feats, delta, 78.0, 45.0)
    assert estimate.is_reliable is True
    assert estimate.ml_prediction is not None
    assert estimate.ml_prediction["predicted_class"] in CLASSES


def test_dataset_routes_and_day_night_theme_persistence():
    with TestClient(app) as client:
        headers = _register_and_headers(client)

        ov_res = client.get("/api/v1/dataset/overview", headers=headers)
        assert ov_res.status_code == 200
        ov = ov_res.json()
        assert ov["total_rows"] >= 360
        assert "evaluation" in ov

        csv_res = client.get("/api/v1/dataset/export", headers=headers)
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.headers["content-type"]
        assert "workload_label" in csv_res.text

        train_res = client.post("/api/v1/dataset/train?include_live_sessions=true", headers=headers)
        assert train_res.status_code == 200
        assert train_res.json()["success"] is True

        # Persist Day / Night theme setting
        put_res = client.put("/api/v1/settings", headers=headers, json={"theme": "day"})
        assert put_res.status_code == 200
        assert put_res.json()["settings"]["theme"] == "day"

        put_night = client.put("/api/v1/settings", headers=headers, json={"theme": "night"})
        assert put_night.status_code == 200
        assert put_night.json()["settings"]["theme"] == "night"
