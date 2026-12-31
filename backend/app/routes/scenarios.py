"""Scenario Lab, Environmental Risk Intelligence, and Navigation Intelligence routes."""

import math
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.environmental_engine import compute_environmental_risk
from app.core.config import get_settings
from app.core.deps import get_current_user
from app.db.database import get_db
from app.db.models import Scenario, User
from app.schemas.monitoring import EnvironmentalSimRequest, ScenarioTickRequest

router = APIRouter(prefix="/api/v1/scenarios", tags=["Scenario Lab & Environment"])


@router.get("")
def list_scenarios(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scenarios = db.query(Scenario).order_by(Scenario.id.asc()).all()
    return {
        "scenarios": [
            {
                "id": s.id,
                "slug": s.slug,
                "name": s.name,
                "description": s.description,
                "traffic_level": s.traffic_level,
                "weather": s.weather,
                "visibility": s.visibility,
                "road_complexity": s.road_complexity,
                "base_environmental_score": s.base_environmental_score,
                "simulated_workload_range": s.simulated_workload_range,
                "simulated_attention_range": s.simulated_attention_range,
                "simulated_blink_rate": s.simulated_blink_rate,
                "risk_profile": s.risk_profile,
            }
            for s in scenarios
        ]
    }


@router.post("/simulate-tick")
def simulate_scenario_tick(
    payload: ScenarioTickRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sc = db.query(Scenario).filter(Scenario.id == payload.scenario_id).first()
    if not sc:
        raise HTTPException(status_code=404, detail="Scenario not found")

    w_min, w_max = sc.simulated_workload_range
    a_min, a_max = sc.simulated_attention_range
    phase = payload.step_index * 0.55
    wave = (math.sin(phase) + 1.0) / 2.0  # deterministic smooth oscillation 0..1

    sim_workload = round(w_min + (w_max - w_min) * wave, 1)
    sim_attention = round(a_max - (a_max - a_min) * wave, 1)
    sim_env = round(min(98.0, sc.base_environmental_score + math.cos(phase) * 4.0), 1)

    if sim_workload < 45:
        classification = "LOW"
        alert_level = "LOW"
    elif sim_workload < 70:
        classification = "MODERATE"
        alert_level = "MODERATE"
    else:
        classification = "HIGH"
        alert_level = "HIGH"

    return {
        "is_simulated": True,
        "label": "SIMULATED",
        "scenario_name": sc.name,
        "elapsed_seconds": payload.elapsed_seconds,
        "simulated_workload": sim_workload,
        "simulated_classification": classification,
        "simulated_environmental_complexity": sim_env,
        "simulated_attention": sim_attention,
        "simulated_blink_rate": round(sc.simulated_blink_rate + math.sin(phase) * 1.2, 1),
        "simulated_risk_indicator": sc.risk_profile,
        "simulated_alert": (
            {
                "level": alert_level,
                "title": f"[SIMULATED] {sc.name} Advisory",
                "message": f"Simulated workload reached {sim_workload}% under {sc.weather} / {sc.traffic_level} conditions.",
            }
            if alert_level in ("MODERATE", "HIGH")
            else None
        ),
    }


@router.post("/environmental-risk")
def evaluate_environmental_risk(
    payload: EnvironmentalSimRequest,
    current_user: User = Depends(get_current_user),
):
    return compute_environmental_risk(
        traffic_status=payload.traffic_status,
        weather_status=payload.weather_status,
        visibility_status=payload.visibility_status,
        road_complexity=payload.road_complexity,
        journey_duration_minutes=payload.journey_duration_minutes,
        navigation_complexity=payload.navigation_complexity,
    )


@router.get("/navigation-context")
def get_navigation_context(current_user: User = Depends(get_current_user)):
    settings = get_settings()
    integrations = settings.external_integrations
    maps_ready = integrations["maps_api_configured"]

    return {
        "source_mode": "LIVE_API" if maps_ready else "DEMONSTRATION_DATA",
        "maps_api_configured": maps_ready,
        "external_integrations": integrations,
        "notice": (
            "Live navigation API key not configured. Route preview and traffic segments below are clearly labeled DEMONSTRATION DATA."
            if not maps_ready
            else "Live navigation integration ready."
        ),
        "routes": [
            {
                "id": "demo-route-1",
                "name": "OMR Tech Corridor → Guindy Interchange (DEMO)",
                "distance_km": 18.4,
                "estimated_duration_min": 38,
                "traffic_complexity": "Moderate-High",
                "weather_context": "Light Evening Haze (Simulated)",
                "environmental_score": 56.0,
                "checkpoints": [
                    {"name": "Sholinganallur Junction", "complexity": "HIGH", "eta_min": 8},
                    {"name": "Perungudi Expressway", "complexity": "MODERATE", "eta_min": 19},
                    {"name": "Madhya Kailash Merge", "complexity": "HIGH", "eta_min": 29},
                    {"name": "Guindy Cloverleaf", "complexity": "MODERATE", "eta_min": 38},
                ],
            },
            {
                "id": "demo-route-2",
                "name": "Outer Ring Bypass Express (DEMO)",
                "distance_km": 24.2,
                "estimated_duration_min": 31,
                "traffic_complexity": "Light",
                "weather_context": "Clear (Simulated)",
                "environmental_score": 26.0,
                "checkpoints": [
                    {"name": "Vandalur Entry Ramp", "complexity": "LOW", "eta_min": 6},
                    {"name": "Tambaram Bypass", "complexity": "LOW", "eta_min": 16},
                    {"name": "Porur Toll Link", "complexity": "MODERATE", "eta_min": 24},
                    {"name": "Guindy Arrival", "complexity": "LOW", "eta_min": 31},
                ],
            },
        ],
    }
