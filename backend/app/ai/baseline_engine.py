"""Personal Cognitive Baseline calibration and deviation analysis."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional
import numpy as np

from app.cv.feature_extractor import BehaviouralFeatures
from app.db.models import DriverBaseline


CALIBRATION_DISCLAIMER = (
    "Short webcam calibration captures an observational reference window for this prototype "
    "and is not a scientifically validated personal cognitive model."
)


@dataclass
class BaselineDelta:
    blink_deviation_ratio: float
    head_movement_ratio: float
    gaze_variance_ratio: float
    facial_movement_ratio: float
    has_personal_baseline: bool


def compute_calibration_summary(observations: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute personal baseline averages from collected reliable calibration frames."""
    reliable = [o for o in observations if o.get("is_reliable")]
    if len(reliable) < 5:
        raise ValueError("At least 5 reliable face-tracked frames are required to save calibration.")

    ears = [float(o["mean_ear"]) for o in reliable]
    gaze_pts = np.array([[float(o["gaze_x"]), float(o["gaze_y"])] for o in reliable])
    gaze_var = float(np.mean(np.var(gaze_pts, axis=0))) if len(reliable) > 1 else 0.05

    yaws = np.array([float(o["head_yaw"]) for o in reliable])
    pitches = np.array([float(o["head_pitch"]) for o in reliable])
    head_mv = (
        float(np.mean(np.abs(np.diff(yaws)) + np.abs(np.diff(pitches)))) / 15.0
        if len(reliable) > 1
        else 0.1
    )
    facial_mv = float(np.mean([float(o.get("facial_activity", 0.05)) for o in reliable]))

    # Estimate blinks from EAR dips below 75% of median EAR
    median_ear = float(np.median(ears))
    blink_thresh = max(0.17, median_ear * 0.78)
    blinks = 0
    in_blink = False
    for e in ears:
        if e < blink_thresh and not in_blink:
            in_blink = True
        elif e >= blink_thresh and in_blink:
            in_blink = False
            blinks += 1

    # Assume ~10 fps capture window unless timestamps specify otherwise
    ts_list = [o.get("timestamp_ms", 0) for o in reliable if o.get("timestamp_ms", 0) > 0]
    if len(ts_list) >= 2 and ts_list[-1] > ts_list[0]:
        dur_min = max(0.1, (ts_list[-1] - ts_list[0]) / 60000.0)
    else:
        dur_min = max(0.1, len(reliable) / 600.0)

    blink_rate = float(np.clip(blinks / dur_min if blinks > 0 else 15.5, 6.0, 35.0))
    quality = float(np.clip(np.mean([float(o.get("tracking_confidence", 0.7)) for o in reliable]), 0.0, 1.0))

    return {
        "baseline_ear": round(median_ear, 4),
        "baseline_blink_rate": round(blink_rate, 2),
        "baseline_head_movement": round(max(0.03, head_mv), 4),
        "baseline_gaze_variance": round(max(0.02, gaze_var), 4),
        "baseline_facial_movement": round(max(0.02, facial_mv), 4),
        "calibration_quality": round(quality, 3),
        "sample_count": len(reliable),
        "disclaimer": CALIBRATION_DISCLAIMER,
    }


def compare_against_baseline(
    features: BehaviouralFeatures,
    baseline: Optional[DriverBaseline],
) -> BaselineDelta:
    """Compute normalized behavioral deviations relative to the driver's active baseline."""
    if baseline is None:
        ref_blink = 16.0
        ref_head = 0.12
        ref_gaze = 0.08
        ref_facial = 0.06
        has_personal = False
    else:
        ref_blink = max(6.0, baseline.baseline_blink_rate)
        ref_head = max(0.04, baseline.baseline_head_movement)
        ref_gaze = max(0.03, baseline.baseline_gaze_variance)
        ref_facial = max(0.03, baseline.baseline_facial_movement)
        has_personal = True

    # Both suppressed blinking (visual overload) and elevated blinking indicate strain
    blink_dev = abs(features.blink_frequency_bpm - ref_blink) / ref_blink
    head_ratio = features.head_movement_rate / ref_head
    gaze_ratio = features.gaze_variance / ref_gaze
    facial_ratio = features.facial_movement_index / ref_facial

    return BaselineDelta(
        blink_deviation_ratio=round(float(np.clip(blink_dev, 0.0, 3.0)), 3),
        head_movement_ratio=round(float(np.clip(head_ratio, 0.0, 4.0)), 3),
        gaze_variance_ratio=round(float(np.clip(gaze_ratio, 0.0, 4.0)), 3),
        facial_movement_ratio=round(float(np.clip(facial_ratio, 0.0, 4.0)), 3),
        has_personal_baseline=has_personal,
    )
