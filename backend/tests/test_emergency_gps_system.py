"""Comprehensive tests for GPS Tracking, Google Maps/Places/Routes, Hazard/Parking Assist & Emergency Notifications."""

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = f"sqlite:///{(BACKEND_DIR / 'test_emergency_nydrix.db').as_posix()}"

from app.ai.eye_closure_engine import EyeClosureMonitor
from app.cv.face_landmarker import FrameObservation
from app.db.database import Base, engine
from app.main import app
from app.services.emergency_notifier import build_email_body, build_sms_body
from app.services.maps_places_service import validate_coordinates


@pytest.fixture(scope="module", autouse=True)
def setup_emg_db():
    db_file = BACKEND_DIR / "test_emergency_nydrix.db"
    if db_file.exists():
        db_file.unlink()
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()
    if db_file.exists():
        db_file.unlink()


def _obs(ear: float) -> FrameObservation:
    return FrameObservation(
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
        left_ear=ear,
        right_ear=ear,
        mean_ear=ear,
        left_eye_openness=90.0 if ear > 0.25 else 5.0,
        right_eye_openness=90.0 if ear > 0.25 else 5.0,
        is_eye_closed=ear < 0.21,
        left_eye_closed=ear < 0.21,
        right_eye_closed=ear < 0.21,
        gaze_x=0.0,
        gaze_y=0.0,
        head_yaw=0.0,
        head_pitch=0.0,
        head_roll=0.0,
        attention_zone="FORWARD",
        facial_activity=0.05,
    )


def test_coordinate_validation_and_eye_trigger_threshold():
    assert validate_coordinates(13.0827, 80.2707) is True
    assert validate_coordinates(0.0, 0.0) is False
    assert validate_coordinates(95.0, 80.0) is False
    assert validate_coordinates(None, 80.0) is False

    # Blink & <10s closure do not trigger CRITICAL emergency
    mon = EyeClosureMonitor(ear_threshold=0.21)
    mon.update(_obs(0.30), now_ts=1.0)
    mon.update(_obs(0.14), now_ts=2.0)
    s9 = mon.update(_obs(0.14), now_ts=11.0)  # 9s closed -> WARNING, not CRITICAL
    assert s9.warning_level == "WARNING"
    s10 = mon.update(_obs(0.14), now_ts=12.1)  # >10s -> CRITICAL
    assert s10.newly_triggered_level == "CRITICAL"


def test_gps_places_emergency_vehicle_hazard_and_contacts_workflow():
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "driver@nydrix.ai", "password": "Nydrix@2026"},
        )
        assert login.status_code == 200
        tok = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {tok}"}

        # 1. GPS permission denied handling
        denied = client.post("/api/location/update", headers=headers, json={"gps_status": "PERMISSION_DENIED"})
        assert denied.status_code == 200
        assert denied.json()["valid_fix"] is False
        assert denied.json()["gps_status"] == "PERMISSION_DENIED"

        # 2. Invalid coordinates rejected
        bad_coords = client.post(
            "/api/location/update",
            headers=headers,
            json={"latitude": 200.0, "longitude": 80.27, "gps_status": "ACTIVE"},
        )
        assert bad_coords.status_code == 422

        # 3. Valid GPS location start & update
        assert client.post("/api/location/start", headers=headers, json={}).status_code == 200
        upd = client.post(
            "/api/location/update",
            headers=headers,
            json={"latitude": 13.0827, "longitude": 80.2707, "accuracy_meters": 12.0, "heading_deg": 45.0},
        )
        assert upd.status_code == 200
        assert upd.json()["valid_fix"] is True
        assert "13.08270" in upd.json()["location"]["maps_link"]

        # 4. Unconfigured Places API never fabricates fake locations
        no_key_parking = client.get("/api/places/parking", headers=headers)
        assert no_key_parking.status_code == 200
        assert no_key_parking.json()["configured"] is False
        assert no_key_parking.json()["places"] == []

        # 5. Mocked Google Places & Routes API responses for Parking, Petrol, Hospital
        mock_places_payload = {
            "status": "OK",
            "results": [
                {
                    "place_id": "pl_1",
                    "name": "Central Safe Bay",
                    "vicinity": "Anna Salai, Chennai",
                    "geometry": {"location": {"lat": 13.0850, "lng": 80.2730}},
                    "opening_hours": {"open_now": True},
                }
            ],
        }
        mock_route_payload = {
            "routes": [
                {
                    "distanceMeters": 420,
                    "duration": "90s",
                    "polyline": {"encodedPolyline": "_p~iF~ps|U_ulLnnqC"},
                }
            ]
        }

        mock_get_resp = MagicMock()
        mock_get_resp.json.return_value = mock_places_payload
        mock_post_resp = MagicMock()
        mock_post_resp.json.return_value = mock_route_payload

        fake_http_client = MagicMock()
        fake_http_client.__enter__.return_value = fake_http_client
        fake_http_client.get.return_value = mock_get_resp
        fake_http_client.post.return_value = mock_post_resp

        with patch("app.core.config.Settings.effective_google_maps_key", new_callable=lambda: property(lambda self: "test-gmaps-key")):
            with patch("app.services.maps_places_service.httpx.Client", return_value=fake_http_client):
                p_res = client.get("/api/places/parking", headers=headers)
                g_res = client.get("/api/places/petrol-stations", headers=headers)
                h_res = client.get("/api/places/hospitals", headers=headers)
                assert len(p_res.json()["places"]) == 1
                assert len(g_res.json()["places"]) == 1
                assert len(h_res.json()["places"]) == 1

                rt = client.post(
                    "/api/places/route",
                    headers=headers,
                    json={"origin_lat": 13.0827, "origin_lng": 80.2707, "dest_lat": 13.0850, "dest_lng": 80.2730},
                )
                assert rt.status_code == 200
                assert rt.json()["route_available"] is True
                assert rt.json()["distance_meters"] == 420.0

        # 6. Emergency contacts (consented vs non-consented)
        c1 = client.post(
            "/api/emergency/contacts",
            headers=headers,
            json={
                "contact_name": "Priya Karthik",
                "mobile_number": "+919876543210",
                "email": "priya@example.com",
                "relationship_label": "Spouse",
                "notification_preference": "SMS_AND_EMAIL",
                "consent_granted": True,
            },
        )
        assert c1.status_code == 200
        c2 = client.post(
            "/api/emergency/contacts",
            headers=headers,
            json={
                "contact_name": "Unconsented Contact",
                "mobile_number": "+919999999999",
                "email": "noconsent@example.com",
                "notification_preference": "SMS_AND_EMAIL",
                "consent_granted": False,
            },
        )
        assert c2.status_code == 200

        # 7. Trigger emergency response -> notifies ONLY consented contact, marks NOT_CONFIGURED honestly when Twilio/SMTP unset
        trig = client.post(
            "/api/emergency/trigger",
            headers=headers,
            json={"eye_closure_duration": 10.6, "trigger_source": "EYE_CLOSURE_10S", "mode": "MODE_A_SIMULATED"},
        )
        assert trig.status_code == 200
        data = trig.json()
        assert data["event"]["trigger_source"] == "EYE_CLOSURE_10S"
        assert data["hazard"]["confirmed_state"] == "SIMULATED_ACTIVE"
        assert data["hazard"]["is_simulated"] is True
        assert len(data["notifications"]) == 2  # 1 SMS + 1 Email for consented contact only
        assert all(n["delivery_status"] == "NOT_CONFIGURED" for n in data["notifications"])

        # Duplicate notification suppression check
        dup = client.post(
            "/api/emergency/notify-contacts",
            headers=headers,
            json={"event_id": data["event"]["id"]},
        )
        assert dup.status_code == 200
        assert dup.json()["notifications_created"] == 0

        # 8. Mode B real vehicle unavailable never pretends real car parked or hazard active
        veh_b = client.post(
            "/api/vehicle/hazard-request",
            headers=headers,
            json={"requested_state": "ACTIVE", "mode": "MODE_B_VEHICLE"},
        )
        assert veh_b.status_code == 200
        assert veh_b.json()["confirmed_state"] == "VEHICLE_UNAVAILABLE"

        park_b = client.post(
            "/api/vehicle/parking-assistance",
            headers=headers,
            json={"mode": "MODE_B_VEHICLE"},
        )
        assert park_b.status_code == 200
        assert park_b.json()["status"] == "VEHICLE_UNAVAILABLE"

        # 9. Emergency WebSocket + history + acknowledge
        with client.websocket_connect(f"/ws/emergency-status?token={tok}") as ws:
            ws.send_json({"type": "status_request"})
            ws_msg = ws.receive_json()
            assert ws_msg["type"] == "emergency_status"
            assert ws_msg["gps_status"] == "ACTIVE"

        hist = client.get("/api/emergency/history", headers=headers)
        assert hist.status_code == 200
        assert len(hist.json()["events"]) >= 1

        ack = client.post("/api/emergency/acknowledge", headers=headers, json={"event_id": data["event"]["id"]})
        assert ack.status_code == 200
        assert ack.json()["response_status"] == "ACKNOWLEDGED"

        # Stop GPS tracking
        assert client.post("/api/location/stop", headers=headers).status_code == 200


def test_sms_and_email_template_contents():
    sms = build_sms_body("Aarav", "13.08270, 80.27070", "https://maps.google.com/?q=13.0827,80.2707", "Central Parking")
    assert "NYDRIX AI EMERGENCY ALERT" in sms
    assert "Aarav" in sms
    assert "Central Parking" in sms

    email = build_email_body("Aarav", "Anna Salai, Chennai", "https://maps.google.com/?q=13.0827,80.2707", "Apollo ER", "Central Parking")
    assert "Dear Emergency Contact," in email
    assert "cannot independently confirm a medical emergency" in email
    assert "Apollo ER" in email
