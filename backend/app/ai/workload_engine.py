"""Experimental Multi-Signal Cognitive Workload Estimation Engine."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Optional
import numpy as np
from sklearn.preprocessing import StandardScaler

from app.ai.baseline_engine import BaselineDelta
from app.ai.dataset_engine import get_dataset_engine
from app.cv.face_landmarker import FrameObservation
from app.cv.feature_extractor import BehaviouralFeatures


WORKLOAD_DISCLAIMER = (
    "Experimental estimate derived from indirect behavioural and contextual signals; "
    "not an objectively measured psychological workload or clinical assessment."
)


@dataclass
class WorkloadEstimate:
    workload_score: float  # 0 - 100 experimental estimate
    classification: str  # LOW | MODERATE | HIGH
    confidence: float  # 0 - 1
    signal_quality: float  # 0 - 1
    is_reliable: bool
    model_type: str
    disclaimer: str
    contributing_indicators: Dict[str, float]
    explanation: str
    ml_prediction: Optional[Dict[str, Any]] = field(default=None)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ExperimentalWorkloadEngine:
    """
    Modular prototype scoring model combining scikit-learn feature scaling
    with interpretable linear weights over behavioural deviations and driving context.
    """

    def __init__(self) -> None:
        # Reference normative feature matrix for StandardScaler calibration
        ref_samples = np.array(
            [
                [0.10, 0.05, 0.15, 0.90, 0.10, 0.20, 0.15],  # calm highway
                [0.35, 0.12, 0.40, 1.40, 0.35, 0.45, 0.35],  # moderate urban
                [0.75, 0.25, 0.80, 2.20, 0.65, 0.75, 0.60],  # high demand
                [1.10, 0.35, 1.10, 2.80, 0.90, 0.90, 0.85],  # overload risk
            ],
            dtype=np.float64,
        )
        self._scaler = StandardScaler().fit(ref_samples)
        # Interpretable weights summing across behavioural + contextual dimensions
        self._weights = np.array([0.14, 0.10, 0.22, 0.16, 0.12, 0.20, 0.06], dtype=np.float64)

    def estimate(
        self,
        obs: FrameObservation,
        features: BehaviouralFeatures,
        delta: BaselineDelta,
        environmental_complexity: float,
        session_duration_minutes: float,
    ) -> WorkloadEstimate:
        if not obs.is_reliable or features.window_sample_count == 0:
            return WorkloadEstimate(
                workload_score=0.0,
                classification="UNRELIABLE",
                confidence=0.0,
                signal_quality=round(obs.tracking_confidence, 3),
                is_reliable=False,
                model_type="EXPERIMENTAL_PROTOTYPE_SCORER_V1",
                disclaimer=WORKLOAD_DISCLAIMER,
                contributing_indicators={},
                explanation=obs.unreliable_reason or "Insufficient reliable face tracking signal.",
            )

        off_road_penalty = max(0.0, 1.0 - features.forward_attention_ratio)
        env_norm = float(np.clip(environmental_complexity / 100.0, 0.0, 1.0))
        duration_factor = float(np.clip(session_duration_minutes / 120.0, 0.0, 1.0))

        raw_vec = np.array(
            [
                [
                    delta.blink_deviation_ratio,
                    features.eye_closure_ratio,
                    features.gaze_change_rate + off_road_penalty * 0.65,
                    delta.head_movement_ratio,
                    delta.facial_movement_ratio,
                    env_norm,
                    duration_factor,
                ]
            ],
            dtype=np.float64,
        )

        z_vec = self._scaler.transform(raw_vec)[0]
        # Weighted z-score mapped through smooth logistic curve into [5, 96]
        linear_logit = float(np.dot(z_vec, self._weights)) * 1.35 + 0.15
        prob = 1.0 / (1.0 + np.exp(-linear_logit))
        workload_score = round(float(np.clip(prob * 100.0, 4.0, 97.0)), 1)

        if workload_score < 45.0:
            classification = "LOW"
        elif workload_score < 70.0:
            classification = "MODERATE"
        else:
            classification = "HIGH"

        # Attribution breakdown (normalized percentage points)
        raw_parts = {
            "gaze_and_attention_shift": max(0.0, (features.gaze_change_rate + off_road_penalty) * 28.0),
            "head_movement_delta": max(0.0, max(0.0, delta.head_movement_ratio - 0.8) * 18.0),
            "blink_pattern_deviation": max(0.0, delta.blink_deviation_ratio * 16.0),
            "environmental_complexity": max(0.0, env_norm * 30.0),
            "facial_activity_and_duration": max(0.0, (delta.facial_movement_ratio * 0.4 + duration_factor) * 12.0),
        }
        total_parts = max(1e-5, sum(raw_parts.values()))
        contributions = {k: round((v / total_parts) * 100.0, 1) for k, v in raw_parts.items()}

        window_factor = min(1.0, features.window_sample_count / 12.0)
        baseline_bonus = 0.08 if delta.has_personal_baseline else 0.0
        confidence = round(float(np.clip(obs.tracking_confidence * 0.58 + window_factor * 0.34 + baseline_bonus, 0.25, 0.96)), 3)
        signal_quality = round(float(np.clip(obs.tracking_confidence * 0.65 + obs.lighting_score * 0.35, 0.0, 1.0)), 3)

        top_driver = max(contributions, key=contributions.get).replace("_", " ")
        explanation = (
            f"Experimental workload estimated at {workload_score}% ({classification}). "
            f"Primary contributing indicator: {top_driver}."
        )

        ml_pred = None
        try:
            ml_pred = get_dataset_engine().predict_probabilities(
                {
                    "blink_frequency_bpm": features.blink_frequency_bpm,
                    "mean_ear": features.mean_ear,
                    "eye_closure_ratio": features.eye_closure_ratio,
                    "eye_closure_duration_ms": features.eye_closure_duration_ms,
                    "gaze_change_rate": features.gaze_change_rate,
                    "gaze_variance": features.gaze_variance,
                    "head_movement_rate": features.head_movement_rate,
                    "facial_movement_index": features.facial_movement_index,
                    "attention_consistency": features.attention_consistency,
                    "environmental_complexity": environmental_complexity,
                    "session_duration_min": session_duration_minutes,
                }
            )
        except Exception:
            ml_pred = None

        return WorkloadEstimate(
            workload_score=workload_score,
            classification=classification,
            confidence=confidence,
            signal_quality=signal_quality,
            is_reliable=True,
            model_type="EXPERIMENTAL_PROTOTYPE_SCORER_V1",
            disclaimer=WORKLOAD_DISCLAIMER,
            contributing_indicators=contributions,
            explanation=explanation,
            ml_prediction=ml_pred,
        )


_workload_engine = ExperimentalWorkloadEngine()


def get_workload_engine() -> ExperimentalWorkloadEngine:
    return _workload_engine
