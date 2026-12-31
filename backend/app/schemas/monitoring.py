"""Monitoring, calibration, environmental, scenario, and settings schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SessionStartRequest(BaseModel):
    session_type: str = Field(default="LIVE_WEBCAM", pattern="^(LIVE_WEBCAM|SCENARIO_SIM)$")
    scenario_id: Optional[int] = None
    traffic_status: str = "Moderate"
    weather_status: str = "Clear"
    visibility_status: str = "Good"
    road_complexity: str = "Standard Highway"
    navigation_complexity: float = Field(default=0.25, ge=0.0, le=1.0)


class SessionStopRequest(BaseModel):
    summary_notes: Optional[str] = None


class FrameAnalysisRequest(BaseModel):
    image_base64: str
    session_id: Optional[int] = None
    calibration_mode: bool = False
    ear_threshold: Optional[float] = Field(None, ge=0.14, le=0.28)
    environmental_context: Optional[Dict[str, Any]] = None


class CalibrationSaveRequest(BaseModel):
    baseline_ear: float = Field(..., gt=0.1, lt=0.6)
    baseline_blink_rate: float = Field(..., ge=2.0, le=50.0)
    baseline_head_movement: float = Field(..., ge=0.0, le=5.0)
    baseline_gaze_variance: float = Field(..., ge=0.0, le=2.0)
    baseline_facial_movement: float = Field(..., ge=0.0, le=2.0)
    calibration_quality: float = Field(..., ge=0.0, le=1.0)
    sample_count: int = Field(..., ge=5)
    notes: Optional[str] = None


class CompanionQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=600)
    session_id: Optional[int] = None


class EnvironmentalSimRequest(BaseModel):
    traffic_status: str = "Moderate"
    weather_status: str = "Clear"
    visibility_status: str = "Good"
    road_complexity: str = "Standard Highway"
    journey_duration_minutes: float = Field(default=15.0, ge=0.0, le=600.0)
    navigation_complexity: float = Field(default=0.25, ge=0.0, le=1.0)


class ScenarioTickRequest(BaseModel):
    scenario_id: int
    elapsed_seconds: int = Field(default=0, ge=0)
    step_index: int = Field(default=0, ge=0)


class SettingsUpdateRequest(BaseModel):
    language: Optional[str] = Field(None, pattern="^(en|ta)$")
    theme: Optional[str] = Field(None, max_length=24)
    alert_sensitivity: Optional[str] = Field(None, pattern="^(low|balanced|high)$")
    sound_enabled: Optional[bool] = None
    auto_focus_mode: Optional[bool] = None
    focus_mode_threshold: Optional[float] = Field(None, ge=40.0, le=95.0)
    camera_resolution: Optional[str] = Field(None, max_length=24)
    target_fps: Optional[int] = Field(None, ge=2, le=30)


class PrivacyUpdateRequest(BaseModel):
    camera_permission_granted: Optional[bool] = None
    local_processing_only: Optional[bool] = None
    store_video_frames: Optional[bool] = None
    store_session_metrics: Optional[bool] = None
    share_anonymized_fleet_metrics: Optional[bool] = None


class AlertActionResponse(BaseModel):
    id: int
    is_acknowledged: bool
    is_resolved: bool
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
