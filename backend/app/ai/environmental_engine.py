"""Contextual Environmental Risk Intelligence (Simulation mode vs configured live APIs)."""

from typing import Any, Dict
import numpy as np

from app.core.config import get_settings


TRAFFIC_WEIGHTS = {
    "light": 12.0,
    "moderate": 35.0,
    "heavy": 68.0,
    "congested": 78.0,
    "severe congestion": 90.0,
}

WEATHER_WEIGHTS = {
    "clear": 8.0,
    "clear night": 35.0,
    "overcast": 20.0,
    "rain": 55.0,
    "heavy rain": 72.0,
    "stormy rain": 86.0,
    "dense fog": 82.0,
}

VISIBILITY_WEIGHTS = {
    "good": 8.0,
    "high (10+ km)": 6.0,
    "moderate": 28.0,
    "low-contrast night": 54.0,
    "reduced": 62.0,
    "reduced (1.5 km)": 62.0,
    "poor (500 m)": 78.0,
    "severe (< 150 m)": 92.0,
}

ROAD_WEIGHTS = {
    "standard highway": 18.0,
    "highway": 18.0,
    "wet highway": 48.0,
    "suburban arterial": 42.0,
    "dense multi-lane urban": 68.0,
    "urban arterial": 60.0,
    "multi-phase junction": 76.0,
    "multi-level interchange": 84.0,
    "fog-bound corridor": 78.0,
    "monotonous interstate": 30.0,
}


def compute_environmental_risk(
    traffic_status: str = "Moderate",
    weather_status: str = "Clear",
    visibility_status: str = "Good",
    road_complexity: str = "Standard Highway",
    journey_duration_minutes: float = 15.0,
    navigation_complexity: float = 0.25,
) -> Dict[str, Any]:
    """Compute contextual environmental complexity score without inventing external live data."""
    settings = get_settings()
    integrations = settings.external_integrations

    t_score = TRAFFIC_WEIGHTS.get(traffic_status.strip().lower(), 38.0)
    w_score = WEATHER_WEIGHTS.get(weather_status.strip().lower(), 25.0)
    v_score = VISIBILITY_WEIGHTS.get(visibility_status.strip().lower(), 25.0)
    r_score = ROAD_WEIGHTS.get(road_complexity.strip().lower(), 35.0)
    dur_bonus = float(np.clip((journey_duration_minutes / 180.0) * 18.0, 0.0, 18.0))
    nav_score = float(np.clip(navigation_complexity * 100.0, 0.0, 100.0))

    complexity_score = round(
        float(
            np.clip(
                t_score * 0.28 + w_score * 0.22 + v_score * 0.22 + r_score * 0.16 + nav_score * 0.12 + dur_bonus * 0.5,
                5.0,
                98.0,
            )
        ),
        1,
    )

    live_api_ready = integrations["weather_api_configured"] and integrations["traffic_api_configured"]
    source_mode = "LIVE_API_READY" if live_api_ready else "SIMULATED"

    return {
        "source_mode": source_mode,
        "external_integrations": integrations,
        "traffic_status": traffic_status,
        "weather_status": weather_status,
        "visibility_status": visibility_status,
        "road_complexity": road_complexity,
        "journey_duration_minutes": round(journey_duration_minutes, 1),
        "navigation_complexity": round(navigation_complexity, 2),
        "complexity_score": complexity_score,
        "contextual_workload_contribution": round(complexity_score * 0.28, 1),
        "notice": (
            "External weather/traffic API keys are not configured; displaying clearly labeled simulation/demonstration context."
            if not live_api_ready
            else "Live external context integrations configured."
        ),
    }
