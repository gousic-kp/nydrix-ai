"""NYDRIX AI FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.db.init_db import init_db
from app.routes import (
    alerts_notifications,
    analytics,
    auth,
    baseline,
    companion,
    dataset,
    emergency_gps,
    eye_monitoring,
    fleet,
    monitoring,
    scenarios,
    sessions,
    settings_privacy,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    description="AI-Powered Driver Cognitive Load Detection and Adaptive Safety System",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(monitoring.router)
app.include_router(baseline.router)
app.include_router(sessions.router)
app.include_router(analytics.router)
app.include_router(scenarios.router)
app.include_router(companion.router)
app.include_router(alerts_notifications.router)
app.include_router(settings_privacy.router)
app.include_router(fleet.router)
app.include_router(eye_monitoring.router)
app.include_router(emergency_gps.router)
app.include_router(dataset.router)


@app.get("/api/v1/health")
def health_check():
    return {
        "status": "ok",
        "service": settings.app_name,
        "tagline": settings.app_tagline,
        "environment": settings.nydrix_env,
        "external_integrations": settings.external_integrations,
    }
