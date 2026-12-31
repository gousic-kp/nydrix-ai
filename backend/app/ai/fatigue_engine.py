"""Separate non-diagnostic Fatigue and Drowsiness observational module."""

from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional
import numpy as np

from app.cv.face_landmarker import FrameObservation
from app.cv.feature_extractor import BehaviouralFeatures
from app.db.models import DriverBaseline


FATIGUE_DISCLAIMER = (
    "Fatigue indicators reflect observable eye-closure and head-posture trends only. "
    "They are separate from cognitive workload and do not diagnose medical conditions."
)


@dataclass
class FatigueEstimate:
    fatigue_score: float  # 0 - 100
    fatigue_level: str  # NORMAL | MILD | ELEVATED
    perclos: float
    eye_aspect_ratio: float
    eye_closure_duration_ms: float
    prolonged_closure_event: bool
    blink_rate_bpm: float
    head_nod_detected: bool
    disclaimer: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def estimate_fatigue(
    obs: FrameObservation,
    features: BehaviouralFeatures,
    baseline: Optional[DriverBaseline] = None,
) -> FatigueEstimate:
    if not obs.is_reliable or features.window_sample_count == 0:
        return FatigueEstimate(
            fatigue_score=0.0,
            fatigue_level="UNRELIABLE",
            perclos=0.0,
            eye_aspect_ratio=0.0,
            eye_closure_duration_ms=0.0,
            prolonged_closure_event=False,
            blink_rate_bpm=0.0,
            head_nod_detected=False,
            disclaimer=FATIGUE_DISCLAIMER,
        )

    ref_ear = baseline.baseline_ear if baseline else 0.29
    ref_blink = baseline.baseline_blink_rate if baseline else 16.0

    # PERCLOS contribution (PERCLOS >= 0.15 strongly elevated)
    perclos_score = float(np.clip((features.eye_closure_ratio / 0.22) * 50.0, 0.0, 50.0))
    # EAR drop relative to personal baseline
    ear_drop = max(0.0, (ref_ear - features.mean_ear) / max(0.1, ref_ear))
    ear_score = float(np.clip(ear_drop * 45.0, 0.0, 22.0))
    # Prolonged closure event spike
    closure_score = 22.0 if features.prolonged_closure_event else float(
        np.clip((features.eye_closure_duration_ms / 420.0) * 14.0, 0.0, 14.0)
    )
    # Slow/heavy blink drift or high blink fatigue drift
    blink_drift = abs(features.blink_frequency_bpm - ref_blink) / max(6.0, ref_blink)
    blink_score = float(np.clip(blink_drift * 10.0, 0.0, 10.0))
    nod_score = 15.0 if features.head_nod_detected else 0.0

    fatigue_score = round(float(np.clip(perclos_score + ear_score + closure_score + blink_score + nod_score, 0.0, 100.0)), 1)

    if fatigue_score < 32.0 and not features.prolonged_closure_event:
        level = "NORMAL"
    elif fatigue_score < 62.0 and not features.prolonged_closure_event:
        level = "MILD"
    else:
        level = "ELEVATED"

    return FatigueEstimate(
        fatigue_score=fatigue_score,
        fatigue_level=level,
        perclos=features.eye_closure_ratio,
        eye_aspect_ratio=features.mean_ear,
        eye_closure_duration_ms=features.eye_closure_duration_ms,
        prolonged_closure_event=features.prolonged_closure_event,
        blink_rate_bpm=features.blink_frequency_bpm,
        head_nod_detected=features.head_nod_detected,
        disclaimer=FATIGUE_DISCLAIMER,
    )
