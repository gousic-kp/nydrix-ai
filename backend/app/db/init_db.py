"""Database initialization, 9 Scenario Lab seeds, and clearly labeled demonstration data."""

from datetime import datetime, timedelta, timezone
import uuid
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.database import Base, engine, SessionLocal
from app.db.models import (
    Alert,
    AttentionMetric,
    CognitiveEvent,
    CognitiveMetric,
    DriverBaseline,
    DriverProfile,
    EnvironmentalCondition,
    FatigueMetric,
    FleetProfile,
    MonitoringSession,
    Notification,
    PrivacyPreference,
    Recommendation,
    Scenario,
    User,
    UserSetting,
)


SCENARIO_SEEDS = [
    {
        "slug": "normal-driving",
        "name": "Normal Driving",
        "description": "Clear daytime arterial highway with predictable traffic flow and standard cognitive demand.",
        "traffic_level": "Light",
        "weather": "Clear",
        "visibility": "High (10+ km)",
        "road_complexity": "Standard Highway",
        "base_environmental_score": 18.0,
        "simulated_workload_range": [20, 35],
        "simulated_attention_range": [84, 96],
        "simulated_blink_rate": 16.0,
        "risk_profile": "LOW",
    },
    {
        "slug": "heavy-traffic",
        "name": "Heavy Traffic",
        "description": "Dense stop-and-go urban corridor with frequent lane merges and braking events.",
        "traffic_level": "Congested",
        "weather": "Clear",
        "visibility": "Good",
        "road_complexity": "Dense Multi-Lane Urban",
        "base_environmental_score": 62.0,
        "simulated_workload_range": [52, 74],
        "simulated_attention_range": [68, 84],
        "simulated_blink_rate": 12.5,
        "risk_profile": "MODERATE",
    },
    {
        "slug": "rainy-weather",
        "name": "Rainy Weather",
        "description": "Heavy rainfall reducing tyre traction and windshield clarity, requiring heightened visual tracking.",
        "traffic_level": "Moderate",
        "weather": "Heavy Rain",
        "visibility": "Reduced (1.5 km)",
        "road_complexity": "Wet Highway",
        "base_environmental_score": 68.0,
        "simulated_workload_range": [55, 76],
        "simulated_attention_range": [66, 82],
        "simulated_blink_rate": 13.0,
        "risk_profile": "MODERATE",
    },
    {
        "slug": "night-driving",
        "name": "Night Driving",
        "description": "Low-ambient-luminance highway driving with oncoming headlight glare and reduced peripheral cues.",
        "traffic_level": "Light-Moderate",
        "weather": "Clear Night",
        "visibility": "Low-Contrast Night",
        "road_complexity": "Unlit Express Corridor",
        "base_environmental_score": 58.0,
        "simulated_workload_range": [48, 70],
        "simulated_attention_range": [70, 85],
        "simulated_blink_rate": 19.5,
        "risk_profile": "MODERATE",
    },
    {
        "slug": "distracted-driving",
        "name": "Distracted Driving",
        "description": "Simulated secondary visual/manual distraction causing frequent downward/off-road gaze shifts.",
        "traffic_level": "Moderate",
        "weather": "Clear",
        "visibility": "Good",
        "road_complexity": "Suburban Arterial",
        "base_environmental_score": 50.0,
        "simulated_workload_range": [70, 92],
        "simulated_attention_range": [38, 62],
        "simulated_blink_rate": 10.5,
        "risk_profile": "HIGH",
    },
    {
        "slug": "complex-intersection",
        "name": "Complex Intersection",
        "description": "Multi-leg urban junction with cyclists, pedestrian crosswalks, and overlapping signal phases.",
        "traffic_level": "Dense",
        "weather": "Overcast",
        "visibility": "Moderate",
        "road_complexity": "Multi-Phase Junction",
        "base_environmental_score": 76.0,
        "simulated_workload_range": [66, 86],
        "simulated_attention_range": [62, 78],
        "simulated_blink_rate": 11.2,
        "risk_profile": "HIGH",
    },
    {
        "slug": "prolonged-driving",
        "name": "Prolonged Driving",
        "description": "Extended 150-minute monotonous highway stint exhibiting rising eye-closure duration and fatigue drift.",
        "traffic_level": "Light",
        "weather": "Clear",
        "visibility": "Good",
        "road_complexity": "Monotonous Interstate",
        "base_environmental_score": 38.0,
        "simulated_workload_range": [58, 79],
        "simulated_attention_range": [54, 74],
        "simulated_blink_rate": 24.0,
        "risk_profile": "HIGH",
    },
    {
        "slug": "poor-visibility",
        "name": "Poor Visibility",
        "description": "Dense morning fog limiting forward sightline below 150 meters and demanding intense gaze focus.",
        "traffic_level": "Moderate",
        "weather": "Dense Fog",
        "visibility": "Severe (< 150 m)",
        "road_complexity": "Fog-Bound Corridor",
        "base_environmental_score": 84.0,
        "simulated_workload_range": [72, 91],
        "simulated_attention_range": [60, 76],
        "simulated_blink_rate": 10.8,
        "risk_profile": "HIGH",
    },
    {
        "slug": "high-environmental-complexity",
        "name": "High Environmental Complexity",
        "description": "Combined heavy traffic, rain, complex signage, and continuous navigation rerouting.",
        "traffic_level": "Severe Congestion",
        "weather": "Stormy Rain",
        "visibility": "Poor (500 m)",
        "road_complexity": "Multi-Level Interchange",
        "base_environmental_score": 92.0,
        "simulated_workload_range": [78, 95],
        "simulated_attention_range": [48, 70],
        "simulated_blink_rate": 9.8,
        "risk_profile": "HIGH",
    },
]


def ensure_user_defaults(db: Session, user: User) -> None:
    """Create profile, default settings, privacy preferences, and initial notification for a user."""
    if not user.profile:
        db.add(
            DriverProfile(
                user_id=user.id,
                vehicle_type="Electric Crossover",
                driving_experience_years=4,
                preferred_shift="Daytime",
                digital_twin_summary={
                    "status": "Awaiting live sessions",
                    "note": "Baseline and session telemetry will personalize this profile.",
                },
            )
        )
    if not user.settings:
        db.add(UserSetting(user_id=user.id))
    if not user.privacy:
        db.add(
            PrivacyPreference(
                user_id=user.id,
                camera_permission_granted=False,
                local_processing_only=True,
                store_video_frames=False,
                store_session_metrics=True,
                share_anonymized_fleet_metrics=False,
                consent_accepted_at=datetime.now(timezone.utc),
            )
        )
    db.flush()


def seed_sample_sessions_for_user(db: Session, user: User) -> None:
    """Seed clearly-labeled DEMO_SAMPLE sessions so first-time evaluation has inspectable analytics."""
    existing = db.query(MonitoringSession).filter(MonitoringSession.user_id == user.id).count()
    if existing > 0:
        return

    now = datetime.now(timezone.utc)
    baseline = DriverBaseline(
        user_id=user.id,
        is_active=True,
        status="CALIBRATED",
        calibration_quality=0.88,
        sample_count=45,
        baseline_ear=0.295,
        baseline_blink_rate=16.2,
        baseline_head_movement=0.11,
        baseline_gaze_variance=0.075,
        baseline_facial_movement=0.048,
        notes="Demonstration baseline profile — recalibrate with your own webcam for personal use.",
        calibrated_at=now - timedelta(days=2),
    )
    db.add(baseline)

    sample_configs = [
        {
            "offset_hours": 36,
            "duration": 1680,
            "avg_w": 36.4,
            "peak_w": 54.0,
            "avg_a": 88.2,
            "avg_f": 18.5,
            "blink": 16.1,
            "alerts": 0,
            "env": "Clear Daylight · Light Traffic (SAMPLE)",
            "w_series": [28, 32, 35, 42, 54, 46, 38, 33, 30, 29],
            "a_series": [92, 90, 89, 84, 80, 85, 89, 91, 90, 92],
            "f_series": [14, 15, 16, 18, 20, 21, 19, 18, 22, 22],
        },
        {
            "offset_hours": 14,
            "duration": 2340,
            "avg_w": 64.8,
            "peak_w": 84.5,
            "avg_a": 71.4,
            "avg_f": 39.2,
            "blink": 12.8,
            "alerts": 2,
            "env": "Evening Rain · Heavy Urban Traffic (SAMPLE)",
            "w_series": [44, 52, 61, 74, 84.5, 79, 68, 63, 62, 60],
            "a_series": [84, 79, 73, 64, 58, 63, 70, 74, 75, 74],
            "f_series": [22, 26, 31, 37, 45, 48, 46, 44, 46, 47],
        },
    ]

    for idx, cfg in enumerate(sample_configs):
        start_t = now - timedelta(hours=cfg["offset_hours"])
        end_t = start_t + timedelta(seconds=cfg["duration"])
        sess = MonitoringSession(
            session_code=f"SAMPLE-{idx+1}-{uuid.uuid4().hex[:6].upper()}",
            user_id=user.id,
            session_type="DEMO_SAMPLE",
            is_simulated=True,
            status="COMPLETED",
            started_at=start_t,
            ended_at=end_t,
            duration_seconds=cfg["duration"],
            avg_workload=cfg["avg_w"],
            peak_workload=cfg["peak_w"],
            avg_attention_score=cfg["avg_a"],
            avg_fatigue_score=cfg["avg_f"],
            avg_blink_rate=cfg["blink"],
            alert_count=cfg["alerts"],
            data_quality=0.92,
            environmental_summary=cfg["env"],
            summary_notes="Clearly labeled demonstration sample session for baseline exploration.",
        )
        db.add(sess)
        db.flush()

        db.add(
            EnvironmentalCondition(
                session_id=sess.id,
                timestamp=start_t,
                source_mode="SIMULATED",
                traffic_status="Light" if idx == 0 else "Heavy",
                weather_status="Clear" if idx == 0 else "Rain",
                visibility_status="Good" if idx == 0 else "Reduced",
                road_complexity="Highway" if idx == 0 else "Urban Arterial",
                navigation_complexity=0.2 if idx == 0 else 0.72,
                journey_duration_minutes=cfg["duration"] / 60.0,
                complexity_score=22.0 if idx == 0 else 71.0,
            )
        )

        step_sec = cfg["duration"] // len(cfg["w_series"])
        zones = ["FORWARD", "FORWARD", "LEFT", "FORWARD", "DOWNWARD", "RIGHT", "FORWARD", "FORWARD", "FORWARD", "FORWARD"]
        for i, w_val in enumerate(cfg["w_series"]):
            ts = start_t + timedelta(seconds=i * step_sec)
            cls_label = "LOW" if w_val < 45 else ("MODERATE" if w_val < 70 else "HIGH")
            db.add(
                CognitiveMetric(
                    session_id=sess.id,
                    timestamp=ts,
                    workload_score=float(w_val),
                    classification=cls_label,
                    confidence=0.86,
                    signal_quality=0.92,
                    is_reliable=True,
                    blink_frequency=cfg["blink"] + (i % 3 - 1) * 0.8,
                    eye_closure_ratio=0.06 if w_val < 65 else 0.14,
                    gaze_change_rate=0.18 if w_val < 60 else 0.48,
                    head_movement_rate=0.14 if w_val < 60 else 0.34,
                    facial_movement_index=0.08 if w_val < 60 else 0.22,
                    environmental_complexity=22.0 if idx == 0 else 71.0,
                    contributing_indicators={
                        "gaze_shift_contribution": round(w_val * 0.3, 1),
                        "blink_deviation": round(w_val * 0.2, 1),
                        "head_motion": round(w_val * 0.22, 1),
                        "context_complexity": round(w_val * 0.28, 1),
                    },
                )
            )
            a_val = cfg["a_series"][i]
            zone = zones[i] if w_val > 50 else "FORWARD"
            db.add(
                AttentionMetric(
                    session_id=sess.id,
                    timestamp=ts,
                    attention_score=float(a_val),
                    attention_zone=zone,
                    gaze_x=0.0 if zone == "FORWARD" else (-0.42 if zone == "LEFT" else (0.44 if zone == "RIGHT" else 0.05)),
                    gaze_y=0.0 if zone != "DOWNWARD" else -0.45,
                    head_yaw=0.0 if zone == "FORWARD" else (-14.0 if zone == "LEFT" else 12.0),
                    head_pitch=-2.0 if zone != "DOWNWARD" else -18.0,
                    head_roll=1.2,
                    consistency_score=float(a_val),
                )
            )
            f_val = cfg["f_series"][i]
            db.add(
                FatigueMetric(
                    session_id=sess.id,
                    timestamp=ts,
                    fatigue_score=float(f_val),
                    fatigue_level="NORMAL" if f_val < 35 else ("MILD" if f_val < 65 else "ELEVATED"),
                    perclos=round(f_val * 0.003, 3),
                    eye_aspect_ratio=0.29 if f_val < 40 else 0.24,
                    eye_closure_duration_ms=140.0 if f_val < 40 else 280.0,
                    prolonged_closure_event=f_val >= 45,
                    blink_rate_bpm=cfg["blink"],
                    head_nod_detected=False,
                )
            )

        db.add(
            CognitiveEvent(
                session_id=sess.id,
                event_type="SESSION_STARTED",
                title="Demonstration Session Initialized",
                explanation="Sample session initialized with baseline reference.",
                metrics_snapshot={"workload": cfg["w_series"][0], "attention": cfg["a_series"][0]},
                timestamp=start_t,
            )
        )
        if cfg["alerts"] > 0:
            peak_t = start_t + timedelta(seconds=4 * step_sec)
            db.add(
                Alert(
                    session_id=sess.id,
                    user_id=user.id,
                    level="HIGH",
                    category="WORKLOAD",
                    title="Elevated Estimated Workload (SAMPLE)",
                    message="Increased gaze transitions and dense rainy traffic raised estimated workload to 84.5%.",
                    explanation="Experimental estimate driven by elevated gaze-change rate and environmental complexity.",
                    is_acknowledged=True,
                    is_resolved=True,
                    acknowledged_at=peak_t + timedelta(seconds=30),
                    resolved_at=peak_t + timedelta(minutes=3),
                    created_at=peak_t,
                )
            )
            db.add(
                CognitiveEvent(
                    session_id=sess.id,
                    event_type="ALERT_GENERATED",
                    title="High Workload Advisory Triggered",
                    explanation="Gaze dispersion and wet urban traffic elevated estimated cognitive demand.",
                    metrics_snapshot={"workload": 84.5, "attention": 58.0},
                    timestamp=peak_t,
                )
            )
        db.add(
            CognitiveEvent(
                session_id=sess.id,
                event_type="SESSION_COMPLETED",
                title="Session Completed",
                explanation=f"Completed {cfg['duration'] // 60} min sample drive with average workload {cfg['avg_w']}%.",
                metrics_snapshot={"avg_workload": cfg["avg_w"], "peak_workload": cfg["peak_w"]},
                timestamp=end_t,
            )
        )
        db.add(
            Recommendation(
                session_id=sess.id,
                user_id=user.id,
                priority="MODERATE" if idx == 1 else "LOW",
                category="FOCUS",
                title="Minimize Navigation Interaction in Heavy Rain" if idx == 1 else "Maintain Steady Scan Cadence",
                action_text=(
                    "Enable Focus Mode during wet urban corridors to defer non-critical notifications."
                    if idx == 1
                    else "Continue periodic mirror checks and steady forward fixation."
                ),
                rationale="Derived from sample session workload peak and downward gaze shift indicators.",
            )
        )

    profile = db.query(DriverProfile).filter(DriverProfile.user_id == user.id).first()
    if profile:
        profile.avg_estimated_workload = 50.6
        profile.avg_attention_score = 79.8
        profile.typical_blink_rate = 14.5
        profile.total_sessions = 2
        profile.total_monitoring_minutes = 67.0
        profile.digital_twin_summary = {
            "status": "Demonstration profile active",
            "dominant_pattern": "Elevated demand in low-visibility urban conditions",
            "data_origin": "DEMO_SAMPLE",
        }

    db.add(
        Notification(
            user_id=user.id,
            category="system",
            severity="INFO",
            title="Welcome to NYDRIX AI",
            message="Sample telemetry is loaded for exploration and clearly marked DEMO_SAMPLE. Start Live Monitoring to collect real webcam measurements.",
        )
    )
    db.commit()


def init_db() -> None:
    """Create all tables and ensure baseline seeds exist."""
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()
    try:
        fleet = db.query(FleetProfile).filter(FleetProfile.organization_code == "NYDRIX-FLEET-01").first()
        if not fleet:
            fleet = FleetProfile(
                name="NYDRIX Autonomous & Safety Research Fleet",
                organization_code="NYDRIX-FLEET-01",
                region="Chennai & Bengaluru Corridor",
                safety_policy_threshold=75.0,
            )
            db.add(fleet)
            db.flush()

        for sc in SCENARIO_SEEDS:
            if not db.query(Scenario).filter(Scenario.slug == sc["slug"]).first():
                db.add(Scenario(**sc))

        # Seed demo driver and fleet admin accounts (with bcrypt-hashed passwords)
        demo_driver = db.query(User).filter(User.email == "driver@nydrix.ai").first()
        if not demo_driver:
            demo_driver = User(
                full_name="Aarav Karthik",
                email="driver@nydrix.ai",
                password_hash=hash_password("Nydrix@2026"),
                role="driver",
                fleet_id=fleet.id,
            )
            db.add(demo_driver)
            db.flush()
            ensure_user_defaults(db, demo_driver)
            seed_sample_sessions_for_user(db, demo_driver)

        demo_admin = db.query(User).filter(User.email == "fleet@nydrix.ai").first()
        if not demo_admin:
            demo_admin = User(
                full_name="Meera Sundaram (Fleet Lead)",
                email="fleet@nydrix.ai",
                password_hash=hash_password("FleetAdmin@2026"),
                role="fleet_admin",
                fleet_id=fleet.id,
            )
            db.add(demo_admin)
            db.flush()
            ensure_user_defaults(db, demo_admin)
            seed_sample_sessions_for_user(db, demo_admin)

        db.commit()
    finally:
        db.close()
