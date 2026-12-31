"""All 17 NYDRIX AI SQLAlchemy database models with explicit relationships and constraints."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# 1. Users
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="driver")  # driver | fleet_admin | admin
    fleet_id = Column(Integer, ForeignKey("fleet_profiles.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    reset_token = Column(String(128), nullable=True)
    reset_token_expires = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    profile = relationship("DriverProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    baselines = relationship("DriverBaseline", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("MonitoringSession", back_populates="user", cascade="all, delete-orphan")
    settings = relationship("UserSetting", back_populates="user", uselist=False, cascade="all, delete-orphan")
    privacy = relationship("PrivacyPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    fleet = relationship("FleetProfile", back_populates="drivers", foreign_keys=[fleet_id])


# 2. DriverProfiles
class DriverProfile(Base):
    __tablename__ = "driver_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    vehicle_type = Column(String(80), nullable=False, default="Sedan / EV")
    driving_experience_years = Column(Integer, nullable=False, default=3)
    preferred_shift = Column(String(40), nullable=False, default="Daytime")
    avg_estimated_workload = Column(Float, nullable=True)
    avg_attention_score = Column(Float, nullable=True)
    typical_blink_rate = Column(Float, nullable=True)
    total_sessions = Column(Integer, nullable=False, default=0)
    total_monitoring_minutes = Column(Float, nullable=False, default=0.0)
    digital_twin_summary = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="profile")


# 3. DriverBaselines
class DriverBaseline(Base):
    __tablename__ = "driver_baselines"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    is_active = Column(Boolean, nullable=False, default=True)
    status = Column(String(32), nullable=False, default="CALIBRATED")  # CALIBRATED | IN_PROGRESS | UNCALIBRATED
    calibration_quality = Column(Float, nullable=False, default=0.0)
    sample_count = Column(Integer, nullable=False, default=0)
    baseline_ear = Column(Float, nullable=False, default=0.29)
    baseline_blink_rate = Column(Float, nullable=False, default=16.0)
    baseline_head_movement = Column(Float, nullable=False, default=0.12)
    baseline_gaze_variance = Column(Float, nullable=False, default=0.08)
    baseline_facial_movement = Column(Float, nullable=False, default=0.05)
    notes = Column(Text, nullable=True)
    calibrated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    user = relationship("User", back_populates="baselines")


# 4. MonitoringSessions
class MonitoringSession(Base):
    __tablename__ = "monitoring_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_code = Column(String(40), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_type = Column(String(32), nullable=False, default="LIVE_WEBCAM")  # LIVE_WEBCAM | DEMO_SAMPLE | SCENARIO_SIM
    scenario_id = Column(Integer, ForeignKey("scenarios.id", ondelete="SET NULL"), nullable=True)
    is_simulated = Column(Boolean, nullable=False, default=False)
    status = Column(String(24), nullable=False, default="ACTIVE")  # ACTIVE | PAUSED | COMPLETED | UNRELIABLE
    started_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    duration_seconds = Column(Integer, nullable=False, default=0)
    avg_workload = Column(Float, nullable=True)
    peak_workload = Column(Float, nullable=True)
    avg_attention_score = Column(Float, nullable=True)
    avg_fatigue_score = Column(Float, nullable=True)
    avg_blink_rate = Column(Float, nullable=True)
    alert_count = Column(Integer, nullable=False, default=0)
    data_quality = Column(Float, nullable=False, default=1.0)
    environmental_summary = Column(String(160), nullable=True)
    summary_notes = Column(Text, nullable=True)

    user = relationship("User", back_populates="sessions")
    scenario = relationship("Scenario")
    cognitive_metrics = relationship("CognitiveMetric", back_populates="session", cascade="all, delete-orphan")
    attention_metrics = relationship("AttentionMetric", back_populates="session", cascade="all, delete-orphan")
    fatigue_metrics = relationship("FatigueMetric", back_populates="session", cascade="all, delete-orphan")
    environmental_conditions = relationship("EnvironmentalCondition", back_populates="session", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="session", cascade="all, delete-orphan")
    events = relationship("CognitiveEvent", back_populates="session", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="session", cascade="all, delete-orphan")


# 5. CognitiveMetrics
class CognitiveMetric(Base):
    __tablename__ = "cognitive_metrics"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    workload_score = Column(Float, nullable=False)  # 0 - 100 experimental estimate
    classification = Column(String(16), nullable=False)  # LOW | MODERATE | HIGH
    confidence = Column(Float, nullable=False)  # 0 - 1
    signal_quality = Column(Float, nullable=False)  # 0 - 1
    is_reliable = Column(Boolean, nullable=False, default=True)
    blink_frequency = Column(Float, nullable=False, default=0.0)
    eye_closure_ratio = Column(Float, nullable=False, default=0.0)
    gaze_change_rate = Column(Float, nullable=False, default=0.0)
    head_movement_rate = Column(Float, nullable=False, default=0.0)
    facial_movement_index = Column(Float, nullable=False, default=0.0)
    environmental_complexity = Column(Float, nullable=False, default=0.0)
    contributing_indicators = Column(JSON, nullable=True)

    session = relationship("MonitoringSession", back_populates="cognitive_metrics")


# 6. AttentionMetrics
class AttentionMetric(Base):
    __tablename__ = "attention_metrics"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    attention_score = Column(Float, nullable=False)  # 0 - 100
    attention_zone = Column(String(24), nullable=False)  # FORWARD | LEFT | RIGHT | DOWNWARD
    gaze_x = Column(Float, nullable=False, default=0.0)  # normalized -1 to 1
    gaze_y = Column(Float, nullable=False, default=0.0)  # normalized -1 to 1
    head_yaw = Column(Float, nullable=False, default=0.0)  # degrees
    head_pitch = Column(Float, nullable=False, default=0.0)  # degrees
    head_roll = Column(Float, nullable=False, default=0.0)  # degrees
    consistency_score = Column(Float, nullable=False, default=100.0)

    session = relationship("MonitoringSession", back_populates="attention_metrics")


# 7. FatigueMetrics
class FatigueMetric(Base):
    __tablename__ = "fatigue_metrics"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    fatigue_score = Column(Float, nullable=False)  # 0 - 100 non-diagnostic indicator
    fatigue_level = Column(String(24), nullable=False)  # NORMAL | MILD | ELEVATED
    perclos = Column(Float, nullable=False, default=0.0)
    eye_aspect_ratio = Column(Float, nullable=False, default=0.3)
    eye_closure_duration_ms = Column(Float, nullable=False, default=0.0)
    prolonged_closure_event = Column(Boolean, nullable=False, default=False)
    blink_rate_bpm = Column(Float, nullable=False, default=15.0)
    head_nod_detected = Column(Boolean, nullable=False, default=False)

    session = relationship("MonitoringSession", back_populates="fatigue_metrics")


# 8. EnvironmentalConditions
class EnvironmentalCondition(Base):
    __tablename__ = "environmental_conditions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    source_mode = Column(String(24), nullable=False, default="SIMULATED")  # SIMULATED | LIVE_API
    traffic_status = Column(String(40), nullable=False, default="Moderate")
    weather_status = Column(String(40), nullable=False, default="Clear")
    visibility_status = Column(String(40), nullable=False, default="Good")
    road_complexity = Column(String(40), nullable=False, default="Standard Highway")
    navigation_complexity = Column(Float, nullable=False, default=0.25)
    journey_duration_minutes = Column(Float, nullable=False, default=0.0)
    complexity_score = Column(Float, nullable=False, default=25.0)  # 0 - 100

    session = relationship("MonitoringSession", back_populates="environmental_conditions")


# 9. Alerts
class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    level = Column(String(20), nullable=False)  # LOW | MODERATE | HIGH | PERSISTENT
    category = Column(String(40), nullable=False)  # WORKLOAD | FATIGUE | ATTENTION | SENSOR
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    explanation = Column(Text, nullable=True)
    is_acknowledged = Column(Boolean, nullable=False, default=False)
    is_resolved = Column(Boolean, nullable=False, default=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    session = relationship("MonitoringSession", back_populates="alerts")


# 18. EyeClosureAlerts (2s / 5s / 10s Continuous Eye-Closure Events)
class EyeClosureAlert(Base):
    __tablename__ = "eye_closure_alerts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=True, index=True)
    event_type = Column(String(40), nullable=False)  # ATTENTION_2S | WARNING_5S | CRITICAL_10S
    alert_level = Column(String(20), nullable=False)  # ATTENTION | WARNING | CRITICAL
    eye_closure_duration = Column(Float, nullable=False, default=0.0)
    message = Column(Text, nullable=False)
    tracking_quality = Column(Float, nullable=False, default=0.0)
    is_acknowledged = Column(Boolean, nullable=False, default=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    session = relationship("MonitoringSession")


# 10. CognitiveEvents
class CognitiveEvent(Base):
    __tablename__ = "cognitive_events"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(48), nullable=False)  # SESSION_STARTED | CALIBRATION_COMPLETED | WORKLOAD_INCREASED | ATTENTION_CHANGED | ALERT_GENERATED | WORKLOAD_REDUCED | SESSION_COMPLETED
    title = Column(String(160), nullable=False)
    explanation = Column(Text, nullable=False)
    metrics_snapshot = Column(JSON, nullable=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    session = relationship("MonitoringSession", back_populates="events")


# 11. Recommendations
class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    priority = Column(String(20), nullable=False, default="MODERATE")
    category = Column(String(40), nullable=False, default="SAFETY")
    title = Column(String(160), nullable=False)
    action_text = Column(Text, nullable=False)
    rationale = Column(Text, nullable=False)
    is_dismissed = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    session = relationship("MonitoringSession", back_populates="recommendations")


# 12. Scenarios
class Scenario(Base):
    __tablename__ = "scenarios"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=False)
    traffic_level = Column(String(32), nullable=False)
    weather = Column(String(32), nullable=False)
    visibility = Column(String(32), nullable=False)
    road_complexity = Column(String(48), nullable=False)
    base_environmental_score = Column(Float, nullable=False)
    simulated_workload_range = Column(JSON, nullable=False)  # [min, max]
    simulated_attention_range = Column(JSON, nullable=False)
    simulated_blink_rate = Column(Float, nullable=False)
    risk_profile = Column(String(24), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


# 13. Notifications
class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(40), nullable=False)  # safety_warning | workload_change | camera_issue | calibration | system | session_update
    severity = Column(String(20), nullable=False, default="INFO")
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, nullable=False, default=False)
    is_acknowledged = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    user = relationship("User", back_populates="notifications")


# 14. UserSettings
class UserSetting(Base):
    __tablename__ = "user_settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    language = Column(String(12), nullable=False, default="en")  # en | ta
    theme = Column(String(24), nullable=False, default="obsidian_orange")
    alert_sensitivity = Column(String(20), nullable=False, default="balanced")  # low | balanced | high
    sound_enabled = Column(Boolean, nullable=False, default=True)
    auto_focus_mode = Column(Boolean, nullable=False, default=True)
    focus_mode_threshold = Column(Float, nullable=False, default=72.0)
    camera_resolution = Column(String(24), nullable=False, default="640x480")
    target_fps = Column(Integer, nullable=False, default=10)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="settings")


# 15. PrivacyPreferences
class PrivacyPreference(Base):
    __tablename__ = "privacy_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    camera_permission_granted = Column(Boolean, nullable=False, default=False)
    local_processing_only = Column(Boolean, nullable=False, default=True)
    store_video_frames = Column(Boolean, nullable=False, default=False)  # Always false by default
    store_session_metrics = Column(Boolean, nullable=False, default=True)
    share_anonymized_fleet_metrics = Column(Boolean, nullable=False, default=False)
    consent_accepted_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="privacy")


# 16. FleetProfiles
class FleetProfile(Base):
    __tablename__ = "fleet_profiles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    organization_code = Column(String(40), unique=True, nullable=False)
    region = Column(String(80), nullable=False, default="South Asia Corridor")
    safety_policy_threshold = Column(Float, nullable=False, default=75.0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    drivers = relationship("User", back_populates="fleet", foreign_keys="User.fleet_id")


# 17. AuditLogs
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(80), nullable=False)
    resource_type = Column(String(48), nullable=False)
    resource_id = Column(String(64), nullable=True)
    details = Column(JSON, nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)


# 19. EmergencyContacts
class EmergencyContact(Base):
    __tablename__ = "emergency_contacts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_name = Column(String(120), nullable=False)
    mobile_number = Column(String(32), nullable=False)
    email = Column(String(255), nullable=False)
    relationship_label = Column(String(64), nullable=False, default="Family")
    notification_preference = Column(String(24), nullable=False, default="SMS_AND_EMAIL")  # SMS_AND_EMAIL | SMS_ONLY | EMAIL_ONLY
    consent_granted = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


# 20. DriverLocations
class DriverLocation(Base):
    __tablename__ = "driver_locations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="SET NULL"), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    accuracy_meters = Column(Float, nullable=True)
    heading_deg = Column(Float, nullable=True)
    speed_mps = Column(Float, nullable=True)
    address = Column(String(320), nullable=True)
    gps_status = Column(String(32), nullable=False, default="INACTIVE")  # ACTIVE | INACTIVE | PERMISSION_DENIED | UNAVAILABLE | INVALID
    tracking_active = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


# 21. LocationHistory
class LocationHistory(Base):
    __tablename__ = "location_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="SET NULL"), nullable=True, index=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    accuracy_meters = Column(Float, nullable=True)
    heading_deg = Column(Float, nullable=True)
    address = Column(String(320), nullable=True)
    recorded_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)


# 22. NearbyPlaces
class NearbyPlace(Base):
    __tablename__ = "nearby_places"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="SET NULL"), nullable=True)
    category = Column(String(32), nullable=False, index=True)  # PARKING | PETROL | HOSPITAL
    place_id = Column(String(128), nullable=True)
    name = Column(String(200), nullable=False)
    address = Column(String(320), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    distance_meters = Column(Float, nullable=False, default=0.0)
    travel_time_seconds = Column(Integer, nullable=True)
    opening_hours = Column(String(160), nullable=True)
    phone_number = Column(String(48), nullable=True)
    availability_info = Column(String(120), nullable=True)
    directions_url = Column(String(500), nullable=True)
    source_mode = Column(String(32), nullable=False, default="GOOGLE_PLACES")
    fetched_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)


# 23. EmergencyEvents
class EmergencyEvent(Base):
    __tablename__ = "emergency_events"

    id = Column(Integer, primary_key=True, index=True)
    event_code = Column(String(48), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="SET NULL"), nullable=True, index=True)
    trigger_source = Column(String(48), nullable=False, default="EYE_CLOSURE_10S")
    eye_closure_duration = Column(Float, nullable=False, default=0.0)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    address = Column(String(320), nullable=True)
    response_status = Column(String(32), nullable=False, default="ACTIVE")  # ACTIVE | ACKNOWLEDGED | RESOLVED
    recommended_parking_name = Column(String(200), nullable=True)
    recommended_hospital_name = Column(String(200), nullable=True)
    is_acknowledged = Column(Boolean, nullable=False, default=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)


# 24. EmergencyNotifications
class EmergencyNotification(Base):
    __tablename__ = "emergency_notifications"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("emergency_events.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id = Column(Integer, ForeignKey("emergency_contacts.id", ondelete="SET NULL"), nullable=True)
    channel = Column(String(16), nullable=False)  # SMS | EMAIL
    recipient = Column(String(255), nullable=False)
    subject = Column(String(255), nullable=True)
    body = Column(Text, nullable=False)
    delivery_status = Column(String(24), nullable=False, default="PENDING")  # SENT | PENDING | FAILED | NOT_CONFIGURED
    provider_response = Column(Text, nullable=True)
    retry_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)


# 25. ParkingRecommendations
class ParkingRecommendation(Base):
    __tablename__ = "parking_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("emergency_events.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    place_name = Column(String(200), nullable=False)
    address = Column(String(320), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    distance_meters = Column(Float, nullable=False, default=0.0)
    travel_time_seconds = Column(Integer, nullable=True)
    route_polyline = Column(Text, nullable=True)
    mode = Column(String(24), nullable=False, default="MODE_A_SIMULATED")  # MODE_A_SIMULATED | MODE_B_VEHICLE
    status = Column(String(32), nullable=False, default="RECOMMENDED")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


# 26. VehicleStatus
class VehicleStatus(Base):
    __tablename__ = "vehicle_status"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    vehicle_connected = Column(Boolean, nullable=False, default=False)
    integration_mode = Column(String(24), nullable=False, default="MODE_A_SIMULATED")
    hazard_status = Column(String(32), nullable=False, default="VEHICLE_UNAVAILABLE")  # ACTIVE | INACTIVE | VEHICLE_UNAVAILABLE
    parking_assist_status = Column(String(40), nullable=False, default="STANDBY")
    speed_kph = Column(Float, nullable=True)
    last_confirmed_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


# 27. HazardEvents
class HazardEvent(Base):
    __tablename__ = "hazard_events"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("emergency_events.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="SET NULL"), nullable=True)
    requested_state = Column(String(24), nullable=False)  # ACTIVE | INACTIVE
    confirmed_state = Column(String(32), nullable=False)  # SIMULATED_ACTIVE | VEHICLE_UNAVAILABLE | ACTIVE | INACTIVE
    mode = Column(String(24), nullable=False, default="MODE_A_SIMULATED")
    status_message = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)


# 28. EmergencyResponseLogs
class EmergencyResponseLog(Base):
    __tablename__ = "emergency_response_logs"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("emergency_events.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("monitoring_sessions.id", ondelete="SET NULL"), nullable=True)
    step_name = Column(String(80), nullable=False)
    status = Column(String(32), nullable=False)  # COMPLETED | SIMULATED | FAILED | SKIPPED | UNAVAILABLE
    details = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
