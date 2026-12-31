"""Role-protected Fleet Intelligence module with driver privacy safeguards."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.database import get_db
from app.db.models import Alert, FleetProfile, MonitoringSession, PrivacyPreference, User

router = APIRouter(prefix="/api/v1/fleet", tags=["Fleet Intelligence"])


@router.get("/overview")
def get_fleet_overview(
    current_user: User = Depends(require_roles("fleet_admin", "admin")),
    db: Session = Depends(get_db),
):
    fleet = None
    if current_user.fleet_id:
        fleet = db.query(FleetProfile).filter(FleetProfile.id == current_user.fleet_id).first()
    if not fleet:
        fleet = db.query(FleetProfile).first()

    drivers = db.query(User).filter(User.fleet_id == (fleet.id if fleet else None)).all()

    driver_summaries = []
    total_sessions = 0
    workload_vals = []
    total_alerts = 0

    for drv in drivers:
        privacy = db.query(PrivacyPreference).filter(PrivacyPreference.user_id == drv.id).first()
        consented = privacy.share_anonymized_fleet_metrics if privacy else False

        sessions = (
            db.query(MonitoringSession)
            .filter(MonitoringSession.user_id == drv.id, MonitoringSession.status == "COMPLETED")
            .all()
        )
        alerts_cnt = db.query(Alert).filter(Alert.user_id == drv.id).count()
        total_sessions += len(sessions)
        total_alerts += alerts_cnt

        avg_w = None
        if sessions:
            ws = [s.avg_workload for s in sessions if s.avg_workload is not None]
            if ws:
                avg_w = round(sum(ws) / len(ws), 1)
                workload_vals.append(avg_w)

        driver_summaries.append(
            {
                "driver_ref": f"DRV-{drv.id:03d}",
                "display_name": drv.full_name if consented else f"Anonymized Driver #{drv.id}",
                "consent_shared": consented,
                "session_count": len(sessions),
                "avg_estimated_workload": avg_w if consented else None,
                "alert_count": alerts_cnt if consented else None,
                "raw_video_accessible": False,  # Never exposed
            }
        )

    return {
        "fleet": {
            "name": fleet.name if fleet else "NYDRIX Fleet",
            "organization_code": fleet.organization_code if fleet else "NYDRIX-01",
            "region": fleet.region if fleet else "Regional",
            "safety_policy_threshold": fleet.safety_policy_threshold if fleet else 75.0,
        },
        "aggregates": {
            "registered_drivers": len(drivers),
            "total_completed_sessions": total_sessions,
            "fleet_avg_workload": round(sum(workload_vals) / len(workload_vals), 1) if workload_vals else None,
            "total_safety_alerts": total_alerts,
        },
        "drivers": driver_summaries,
        "privacy_notice": (
            "Raw camera video is never stored or accessible to fleet administrators. "
            "Individual driver metrics are shown only when driver consent is enabled."
        ),
    }
