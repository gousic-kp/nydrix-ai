"""Analytics, Predictive Intelligence, Attention Heatmap, and Driver Digital Twin routes."""

from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.ai.predictive_engine import analyze_overload_risk
from app.core.deps import get_current_user
from app.db.database import get_db
from app.db.models import (
    Alert,
    AttentionMetric,
    CognitiveMetric,
    DriverBaseline,
    DriverProfile,
    FatigueMetric,
    MonitoringSession,
    Recommendation,
    User,
)

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics & Intelligence"])


@router.get("/dashboard")
def get_dashboard_summary(
    include_sample: bool = Query(True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(MonitoringSession).filter(MonitoringSession.user_id == current_user.id)
    if not include_sample:
        q = q.filter(MonitoringSession.is_simulated == False)

    sessions = q.order_by(MonitoringSession.started_at.desc()).limit(20).all()
    latest = sessions[0] if sessions else None
    active_session = next((s for s in sessions if s.status == "ACTIVE"), None)

    baseline = (
        db.query(DriverBaseline)
        .filter(DriverBaseline.user_id == current_user.id, DriverBaseline.is_active == True)
        .order_by(DriverBaseline.calibrated_at.desc())
        .first()
    )
    profile = db.query(DriverProfile).filter(DriverProfile.user_id == current_user.id).first()

    recent_alerts = (
        db.query(Alert)
        .filter(Alert.user_id == current_user.id)
        .order_by(Alert.created_at.desc())
        .limit(6)
        .all()
    )
    recs = (
        db.query(Recommendation)
        .filter(Recommendation.user_id == current_user.id, Recommendation.is_dismissed == False)
        .order_by(Recommendation.created_at.desc())
        .limit(4)
        .all()
    )

    trend_points = []
    latest_cog = None
    latest_att = None
    latest_fat = None

    if latest:
        cogs = (
            db.query(CognitiveMetric)
            .filter(CognitiveMetric.session_id == latest.id)
            .order_by(CognitiveMetric.timestamp.asc())
            .all()
        )
        atts = (
            db.query(AttentionMetric)
            .filter(AttentionMetric.session_id == latest.id)
            .order_by(AttentionMetric.timestamp.asc())
            .all()
        )
        fats = (
            db.query(FatigueMetric)
            .filter(FatigueMetric.session_id == latest.id)
            .order_by(FatigueMetric.timestamp.asc())
            .all()
        )
        latest_cog = cogs[-1] if cogs else None
        latest_att = atts[-1] if atts else None
        latest_fat = fats[-1] if fats else None
        for idx, c in enumerate(cogs[-24:]):
            a_score = atts[idx].attention_score if idx < len(atts) else (latest.avg_attention_score or 80.0)
            f_score = fats[idx].fatigue_score if idx < len(fats) else 20.0
            trend_points.append(
                {
                    "label": c.timestamp.strftime("%H:%M:%S") if c.timestamp else f"T{idx}",
                    "workload": c.workload_score,
                    "attention": a_score,
                    "fatigue": f_score,
                    "env_complexity": c.environmental_complexity,
                }
            )

    return {
        "has_sessions": len(sessions) > 0,
        "latest_session": {
            "id": latest.id,
            "session_code": latest.session_code,
            "session_type": latest.session_type,
            "is_simulated": latest.is_simulated,
            "status": latest.status,
            "duration_seconds": latest.duration_seconds,
            "avg_workload": latest.avg_workload,
            "peak_workload": latest.peak_workload,
            "avg_attention_score": latest.avg_attention_score,
            "avg_fatigue_score": latest.avg_fatigue_score,
            "data_quality": latest.data_quality,
        }
        if latest
        else None,
        "active_session_id": active_session.id if active_session else None,
        "current_metrics": {
            "workload_score": latest_cog.workload_score if latest_cog else (latest.avg_workload if latest else None),
            "classification": latest_cog.classification if latest_cog else "LOW",
            "confidence": latest_cog.confidence if latest_cog else 0.0,
            "attention_score": latest_att.attention_score if latest_att else (latest.avg_attention_score if latest else None),
            "fatigue_score": latest_fat.fatigue_score if latest_fat else (latest.avg_fatigue_score if latest else None),
            "fatigue_level": latest_fat.fatigue_level if latest_fat else "NORMAL",
        },
        "baseline_calibrated": baseline is not None,
        "baseline_quality": baseline.calibration_quality if baseline else 0.0,
        "trend": trend_points,
        "recent_alerts": [
            {
                "id": a.id,
                "level": a.level,
                "category": a.category,
                "title": a.title,
                "message": a.message,
                "is_acknowledged": a.is_acknowledged,
                "created_at": a.created_at,
            }
            for a in recent_alerts
        ],
        "recommendations": [
            {
                "id": r.id,
                "priority": r.priority,
                "category": r.category,
                "title": r.title,
                "action_text": r.action_text,
                "rationale": r.rationale,
            }
            for r in recs
        ],
        "performance_summary": {
            "total_sessions": len(sessions),
            "live_sessions": sum(1 for s in sessions if not s.is_simulated),
            "sample_sessions": sum(1 for s in sessions if s.is_simulated),
            "avg_workload": profile.avg_estimated_workload if profile else None,
            "avg_attention": profile.avg_attention_score if profile else None,
        },
    }


@router.get("/overview")
def get_full_analytics(
    days: int = Query(30, ge=1, le=365),
    session_id: Optional[int] = None,
    data_filter: str = Query("all", pattern="^(all|live_only|sample_only)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    q = db.query(MonitoringSession).filter(
        MonitoringSession.user_id == current_user.id,
        MonitoringSession.started_at >= cutoff,
    )
    if data_filter == "live_only":
        q = q.filter(MonitoringSession.is_simulated == False)
    elif data_filter == "sample_only":
        q = q.filter(MonitoringSession.is_simulated == True)
    if session_id:
        q = q.filter(MonitoringSession.id == session_id)

    sessions = q.order_by(MonitoringSession.started_at.asc()).all()
    session_ids = [s.id for s in sessions]

    if not session_ids:
        return {
            "sessions_count": 0,
            "time_series": [],
            "workload_distribution": {"LOW": 0, "MODERATE": 0, "HIGH": 0},
            "session_comparison": [],
            "attention_zones": {"FORWARD": 0, "LEFT": 0, "RIGHT": 0, "DOWNWARD": 0},
            "alert_frequency": [],
            "data_origin_breakdown": {"live": 0, "sample_or_sim": 0},
        }

    cogs = (
        db.query(CognitiveMetric)
        .filter(CognitiveMetric.session_id.in_(session_ids))
        .order_by(CognitiveMetric.timestamp.asc())
        .all()
    )
    atts = (
        db.query(AttentionMetric)
        .filter(AttentionMetric.session_id.in_(session_ids))
        .order_by(AttentionMetric.timestamp.asc())
        .all()
    )
    fats = (
        db.query(FatigueMetric)
        .filter(FatigueMetric.session_id.in_(session_ids))
        .order_by(FatigueMetric.timestamp.asc())
        .all()
    )
    alerts = db.query(Alert).filter(Alert.session_id.in_(session_ids)).all()

    att_by_idx = atts
    fat_by_idx = fats
    time_series = []
    dist = {"LOW": 0, "MODERATE": 0, "HIGH": 0}

    for idx, c in enumerate(cogs[-120:]):
        if c.classification in dist:
            dist[c.classification] += 1
        a_val = att_by_idx[idx].attention_score if idx < len(att_by_idx) else 80.0
        f_val = fat_by_idx[idx].fatigue_score if idx < len(fat_by_idx) else 20.0
        time_series.append(
            {
                "time": c.timestamp.strftime("%m/%d %H:%M") if c.timestamp else f"#{idx}",
                "workload": c.workload_score,
                "attention": a_val,
                "blink_rate": c.blink_frequency,
                "fatigue": f_val,
                "env_complexity": c.environmental_complexity,
            }
        )

    zone_counts: Dict[str, int] = {"FORWARD": 0, "LEFT": 0, "RIGHT": 0, "DOWNWARD": 0}
    for a in atts:
        if a.attention_zone in zone_counts:
            zone_counts[a.attention_zone] += 1

    alert_by_cat: Dict[str, int] = {}
    for al in alerts:
        alert_by_cat[al.category] = alert_by_cat.get(al.category, 0) + 1

    return {
        "sessions_count": len(sessions),
        "time_series": time_series,
        "workload_distribution": dist,
        "session_comparison": [
            {
                "session_code": s.session_code,
                "origin": "SAMPLE/SIM" if s.is_simulated else "LIVE",
                "avg_workload": s.avg_workload or 0.0,
                "peak_workload": s.peak_workload or 0.0,
                "avg_attention": s.avg_attention_score or 0.0,
                "alerts": s.alert_count,
            }
            for s in sessions[-10:]
        ],
        "attention_zones": zone_counts,
        "alert_frequency": [{"category": k, "count": v} for k, v in alert_by_cat.items()],
        "data_origin_breakdown": {
            "live": sum(1 for s in sessions if not s.is_simulated),
            "sample_or_sim": sum(1 for s in sessions if s.is_simulated),
        },
    }


@router.get("/predictive")
def get_predictive_intelligence(
    session_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if session_id:
        sess = (
            db.query(MonitoringSession)
            .filter(MonitoringSession.id == session_id, MonitoringSession.user_id == current_user.id)
            .first()
        )
    else:
        sess = (
            db.query(MonitoringSession)
            .filter(MonitoringSession.user_id == current_user.id)
            .order_by(MonitoringSession.started_at.desc())
            .first()
        )

    if not sess:
        return analyze_overload_risk([], [])

    cogs = (
        db.query(CognitiveMetric)
        .filter(CognitiveMetric.session_id == sess.id, CognitiveMetric.is_reliable == True)
        .order_by(CognitiveMetric.timestamp.asc())
        .all()
    )
    atts = (
        db.query(AttentionMetric)
        .filter(AttentionMetric.session_id == sess.id)
        .order_by(AttentionMetric.timestamp.asc())
        .all()
    )
    result = analyze_overload_risk(
        [c.workload_score for c in cogs],
        [a.attention_score for a in atts],
    )
    result["session_code"] = sess.session_code
    result["is_simulated"] = sess.is_simulated
    return result


@router.get("/attention-heatmap")
def get_attention_heatmap(
    session_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if session_id:
        sess = (
            db.query(MonitoringSession)
            .filter(MonitoringSession.id == session_id, MonitoringSession.user_id == current_user.id)
            .first()
        )
    else:
        sess = (
            db.query(MonitoringSession)
            .filter(MonitoringSession.user_id == current_user.id)
            .order_by(MonitoringSession.started_at.desc())
            .first()
        )

    if not sess:
        return {
            "session_code": None,
            "zones": {"FORWARD": 0, "LEFT": 0, "RIGHT": 0, "DOWNWARD": 0},
            "points": [],
            "timeline": [],
            "disclaimer": "Estimated visual attention directions only, not verified road awareness.",
        }

    atts = (
        db.query(AttentionMetric)
        .filter(AttentionMetric.session_id == sess.id)
        .order_by(AttentionMetric.timestamp.asc())
        .all()
    )
    zones = {"FORWARD": 0, "LEFT": 0, "RIGHT": 0, "DOWNWARD": 0}
    for a in atts:
        if a.attention_zone in zones:
            zones[a.attention_zone] += 1

    return {
        "session_code": sess.session_code,
        "is_simulated": sess.is_simulated,
        "zones": zones,
        "points": [
            {
                "x": a.gaze_x,
                "y": a.gaze_y,
                "zone": a.attention_zone,
                "yaw": a.head_yaw,
                "pitch": a.head_pitch,
            }
            for a in atts[-80:]
        ],
        "timeline": [
            {
                "time": a.timestamp.strftime("%H:%M:%S") if a.timestamp else "",
                "consistency": a.consistency_score,
                "zone": a.attention_zone,
                "yaw": a.head_yaw,
                "pitch": a.head_pitch,
            }
            for a in atts[-40:]
        ],
        "disclaimer": "Estimated visual attention directions derived from gaze and head orientation, not verified road awareness.",
    }


@router.get("/digital-twin")
def get_driver_digital_twin(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(DriverProfile).filter(DriverProfile.user_id == current_user.id).first()
    baseline = (
        db.query(DriverBaseline)
        .filter(DriverBaseline.user_id == current_user.id, DriverBaseline.is_active == True)
        .order_by(DriverBaseline.calibrated_at.desc())
        .first()
    )
    sessions = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.user_id == current_user.id)
        .order_by(MonitoringSession.started_at.desc())
        .limit(10)
        .all()
    )
    recs = (
        db.query(Recommendation)
        .filter(Recommendation.user_id == current_user.id)
        .order_by(Recommendation.created_at.desc())
        .limit(5)
        .all()
    )
    return {
        "driver": {
            "full_name": current_user.full_name,
            "email": current_user.email,
            "vehicle_type": profile.vehicle_type if profile else "Sedan / EV",
            "driving_experience_years": profile.driving_experience_years if profile else 0,
            "preferred_shift": profile.preferred_shift if profile else "Daytime",
            "avg_estimated_workload": profile.avg_estimated_workload if profile else None,
            "avg_attention_score": profile.avg_attention_score if profile else None,
            "typical_blink_rate": profile.typical_blink_rate if profile else None,
            "total_sessions": profile.total_sessions if profile else 0,
            "total_monitoring_minutes": profile.total_monitoring_minutes if profile else 0.0,
            "digital_twin_summary": profile.digital_twin_summary if profile else None,
        },
        "baseline": {
            "status": baseline.status,
            "calibration_quality": baseline.calibration_quality,
            "baseline_ear": baseline.baseline_ear,
            "baseline_blink_rate": baseline.baseline_blink_rate,
            "baseline_head_movement": baseline.baseline_head_movement,
            "calibrated_at": baseline.calibrated_at,
        }
        if baseline
        else None,
        "recent_sessions": [
            {
                "id": s.id,
                "session_code": s.session_code,
                "session_type": s.session_type,
                "is_simulated": s.is_simulated,
                "avg_workload": s.avg_workload,
                "avg_attention_score": s.avg_attention_score,
                "avg_fatigue_score": s.avg_fatigue_score,
                "started_at": s.started_at,
            }
            for s in sessions[:5]
        ],
        "recommendations": [
            {"id": r.id, "title": r.title, "action_text": r.action_text, "priority": r.priority}
            for r in recs
        ],
        "transparency_note": (
            "Your Driver Digital Twin summarizes saved baseline statistics and completed monitoring sessions. "
            "Live webcam sessions are prioritized over demonstration samples."
        ),
    }
