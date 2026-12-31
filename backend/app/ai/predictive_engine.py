"""Predictive Cognitive Overload trend analyzer (non-deterministic short-term risk)."""

from typing import Any, Dict, List
import numpy as np


PREDICTION_DISCLAIMER = (
    "Short-term overload risk is an experimental probabilistic trend indicator based on recent observations "
    "and is not a guaranteed prediction of future events."
)


def analyze_overload_risk(
    workload_series: List[float],
    attention_series: List[float],
) -> Dict[str, Any]:
    """Estimate short-term elevated-workload risk when sufficient historical samples exist."""
    n = len(workload_series)
    if n < 4:
        return {
            "sufficient_data": False,
            "current_workload": workload_series[-1] if workload_series else None,
            "trend_direction": "INSUFFICIENT_DATA",
            "slope_per_step": 0.0,
            "risk_category": "INSUFFICIENT_DATA",
            "risk_score": 0.0,
            "confidence": 0.0,
            "contributing_observations": [
                "Collect at least 4 reliable monitoring intervals to estimate short-term workload trend."
            ],
            "recommendation": "Continue baseline monitoring until sufficient trend history is available.",
            "disclaimer": PREDICTION_DISCLAIMER,
        }

    recent_w = np.array(workload_series[-15:], dtype=np.float64)
    recent_a = np.array(attention_series[-15:], dtype=np.float64) if attention_series else np.array([80.0])

    x = np.arange(len(recent_w), dtype=np.float64)
    slope = float(np.polyfit(x, recent_w, 1)[0]) if len(recent_w) >= 2 else 0.0
    current_w = float(recent_w[-1])
    high_ratio = float(np.mean(recent_w >= 68.0))
    low_att_ratio = float(np.mean(recent_a < 65.0))

    projected_next = float(np.clip(current_w + slope * 3.0, 0.0, 100.0))
    risk_score = round(
        float(
            np.clip(
                current_w * 0.45 + max(0.0, slope) * 4.5 + high_ratio * 28.0 + low_att_ratio * 22.0,
                0.0,
                98.0,
            )
        ),
        1,
    )

    if slope > 1.2:
        trend_dir = "RISING"
    elif slope < -1.2:
        trend_dir = "IMPROVING"
    else:
        trend_dir = "STABLE"

    if risk_score >= 68.0 or projected_next >= 76.0:
        risk_category = "HIGH"
        recommendation = "Consider activating Focus Mode, deferring navigation changes, and planning a short rest stop."
    elif risk_score >= 44.0 or trend_dir == "RISING":
        risk_category = "ELEVATED"
        recommendation = "Monitor workload closely; minimize secondary visual tasks and maintain generous following distance."
    else:
        risk_category = "LOW"
        recommendation = "Observed trend remains steady. Continue standard situational awareness."

    observations = []
    if slope > 1.0:
        observations.append(f"Workload estimate rising at +{slope:.1f} pts per recent interval.")
    if high_ratio > 0.3:
        observations.append(f"{int(high_ratio * 100)}% of recent samples reached elevated workload (>= 68%).")
    if low_att_ratio > 0.25:
        observations.append(f"Reduced forward attention consistency observed in {int(low_att_ratio * 100)}% of recent samples.")
    if not observations:
        observations.append("Recent behavioural indicators remain within steady bounds.")

    confidence = round(float(np.clip(0.35 + min(len(recent_w), 15) * 0.038, 0.35, 0.90)), 2)

    return {
        "sufficient_data": True,
        "current_workload": round(current_w, 1),
        "projected_short_term_estimate": round(projected_next, 1),
        "trend_direction": trend_dir,
        "slope_per_step": round(slope, 2),
        "risk_category": risk_category,
        "risk_score": risk_score,
        "confidence": confidence,
        "contributing_observations": observations,
        "recommendation": recommendation,
        "disclaimer": PREDICTION_DISCLAIMER,
    }
