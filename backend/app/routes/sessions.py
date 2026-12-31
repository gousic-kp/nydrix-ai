"""Session History, Timeline, Comparison, and PDF Report export routes."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.database import get_db
from app.db.models import (
    Alert,
    AttentionMetric,
    CognitiveEvent,
    CognitiveMetric,
    DriverProfile,
    EnvironmentalCondition,
    FatigueMetric,
    MonitoringSession,
    Recommendation,
    User,
)
from app.services.pdf_report import generate_session_pdf_bytes

router = APIRouter(prefix="/api/v1/sessions", tags=["Sessions & Reports"])


@router.get("")
def list_sessions(
    session_type: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(MonitoringSession).filter(MonitoringSession.user_id == current_user.id)
    if session_type:
        q = q.filter(MonitoringSession.session_type == session_type)
    sessions = q.order_by(MonitoringSession.started_at.desc()).limit(100).all()

    return {
        "sessions": [
            {
                "id": s.id,
                "session_code": s.session_code,
                "session_type": s.session_type,
                "is_simulated": s.is_simulated,
                "status": s.status,
                "started_at": s.started_at,
                "ended_at": s.ended_at,
                "duration_seconds": s.duration_seconds,
                "avg_workload": s.avg_workload,
                "peak_workload": s.peak_workload,
                "avg_attention_score": s.avg_attention_score,
                "avg_fatigue_score": s.avg_fatigue_score,
                "avg_blink_rate": s.avg_blink_rate,
                "alert_count": s.alert_count,
                "data_quality": s.data_quality,
                "environmental_summary": s.environmental_summary,
            }
            for s in sessions
        ]
    }


@router.get("/compare")
def compare_sessions(
    session_a_id: int,
    session_b_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sa = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.id == session_a_id, MonitoringSession.user_id == current_user.id)
        .first()
    )
    sb = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.id == session_b_id, MonitoringSession.user_id == current_user.id)
        .first()
    )
    if not sa or not sb:
        raise HTTPException(status_code=404, detail="One or both sessions not found")

    comparable = sa.is_simulated == sb.is_simulated
    deltas = {
        "avg_workload_delta": round((sa.avg_workload or 0) - (sb.avg_workload or 0), 2),
        "peak_workload_delta": round((sa.peak_workload or 0) - (sb.peak_workload or 0), 2),
        "avg_attention_delta": round((sa.avg_attention_score or 0) - (sb.avg_attention_score or 0), 2),
        "avg_blink_rate_delta": round((sa.avg_blink_rate or 0) - (sb.avg_blink_rate or 0), 2),
        "alert_count_delta": (sa.alert_count or 0) - (sb.alert_count or 0),
    }

    return {
        "comparable_data_types": comparable,
        "comparison_note": (
            "Both sessions share the same data origin."
            if comparable
            else "Caution: comparing a simulated/demo session against a live webcam session."
        ),
        "session_a": {
            "id": sa.id,
            "session_code": sa.session_code,
            "session_type": sa.session_type,
            "is_simulated": sa.is_simulated,
            "duration_seconds": sa.duration_seconds,
            "avg_workload": sa.avg_workload,
            "peak_workload": sa.peak_workload,
            "avg_attention_score": sa.avg_attention_score,
            "avg_blink_rate": sa.avg_blink_rate,
            "alert_count": sa.alert_count,
            "environmental_summary": sa.environmental_summary,
        },
        "session_b": {
            "id": sb.id,
            "session_code": sb.session_code,
            "session_type": sb.session_type,
            "is_simulated": sb.is_simulated,
            "duration_seconds": sb.duration_seconds,
            "avg_workload": sb.avg_workload,
            "peak_workload": sb.peak_workload,
            "avg_attention_score": sb.avg_attention_score,
            "avg_blink_rate": sb.avg_blink_rate,
            "alert_count": sb.alert_count,
            "environmental_summary": sb.environmental_summary,
        },
        "deltas": deltas,
    }


@router.get("/{session_id}")
def get_session_detail(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sess = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.id == session_id, MonitoringSession.user_id == current_user.id)
        .first()
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    cog = (
        db.query(CognitiveMetric)
        .filter(CognitiveMetric.session_id == sess.id)
        .order_by(CognitiveMetric.timestamp.asc())
        .all()
    )
    att = (
        db.query(AttentionMetric)
        .filter(AttentionMetric.session_id == sess.id)
        .order_by(AttentionMetric.timestamp.asc())
        .all()
    )
    fat = (
        db.query(FatigueMetric)
        .filter(FatigueMetric.session_id == sess.id)
        .order_by(FatigueMetric.timestamp.asc())
        .all()
    )
    events = (
        db.query(CognitiveEvent)
        .filter(CognitiveEvent.session_id == sess.id)
        .order_by(CognitiveEvent.timestamp.asc())
        .all()
    )
    alerts = (
        db.query(Alert)
        .filter(Alert.session_id == sess.id)
        .order_by(Alert.created_at.desc())
        .all()
    )
    recs = db.query(Recommendation).filter(Recommendation.session_id == sess.id).all()
    env = db.query(EnvironmentalCondition).filter(EnvironmentalCondition.session_id == sess.id).all()

    return {
        "session": {
            "id": sess.id,
            "session_code": sess.session_code,
            "session_type": sess.session_type,
            "is_simulated": sess.is_simulated,
            "status": sess.status,
            "started_at": sess.started_at,
            "ended_at": sess.ended_at,
            "duration_seconds": sess.duration_seconds,
            "avg_workload": sess.avg_workload,
            "peak_workload": sess.peak_workload,
            "avg_attention_score": sess.avg_attention_score,
            "avg_fatigue_score": sess.avg_fatigue_score,
            "avg_blink_rate": sess.avg_blink_rate,
            "alert_count": sess.alert_count,
            "data_quality": sess.data_quality,
            "environmental_summary": sess.environmental_summary,
            "summary_notes": sess.summary_notes,
        },
        "cognitive_metrics": [
            {
                "id": m.id,
                "timestamp": m.timestamp,
                "workload_score": m.workload_score,
                "classification": m.classification,
                "confidence": m.confidence,
                "signal_quality": m.signal_quality,
                "is_reliable": m.is_reliable,
                "blink_frequency": m.blink_frequency,
                "eye_closure_ratio": m.eye_closure_ratio,
                "gaze_change_rate": m.gaze_change_rate,
                "head_movement_rate": m.head_movement_rate,
                "environmental_complexity": m.environmental_complexity,
                "contributing_indicators": m.contributing_indicators,
            }
            for m in cog
        ],
        "attention_metrics": [
            {
                "id": m.id,
                "timestamp": m.timestamp,
                "attention_score": m.attention_score,
                "attention_zone": m.attention_zone,
                "gaze_x": m.gaze_x,
                "gaze_y": m.gaze_y,
                "head_yaw": m.head_yaw,
                "head_pitch": m.head_pitch,
                "head_roll": m.head_roll,
                "consistency_score": m.consistency_score,
            }
            for m in att
        ],
        "fatigue_metrics": [
            {
                "id": m.id,
                "timestamp": m.timestamp,
                "fatigue_score": m.fatigue_score,
                "fatigue_level": m.fatigue_level,
                "perclos": m.perclos,
                "eye_aspect_ratio": m.eye_aspect_ratio,
                "eye_closure_duration_ms": m.eye_closure_duration_ms,
                "prolonged_closure_event": m.prolonged_closure_event,
                "blink_rate_bpm": m.blink_rate_bpm,
                "head_nod_detected": m.head_nod_detected,
            }
            for m in fat
        ],
        "events": [
            {
                "id": e.id,
                "event_type": e.event_type,
                "title": e.title,
                "explanation": e.explanation,
                "metrics_snapshot": e.metrics_snapshot,
                "timestamp": e.timestamp,
            }
            for e in events
        ],
        "alerts": [
            {
                "id": a.id,
                "level": a.level,
                "category": a.category,
                "title": a.title,
                "message": a.message,
                "explanation": a.explanation,
                "is_acknowledged": a.is_acknowledged,
                "is_resolved": a.is_resolved,
                "created_at": a.created_at,
            }
            for a in alerts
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
        "environmental_conditions": [
            {
                "source_mode": ec.source_mode,
                "traffic_status": ec.traffic_status,
                "weather_status": ec.weather_status,
                "visibility_status": ec.visibility_status,
                "road_complexity": ec.road_complexity,
                "complexity_score": ec.complexity_score,
            }
            for ec in env
        ],
    }


@router.get("/{session_id}/report.pdf")
def export_session_pdf(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sess = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.id == session_id, MonitoringSession.user_id == current_user.id)
        .first()
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    profile = db.query(DriverProfile).filter(DriverProfile.user_id == current_user.id).first()
    cog = db.query(CognitiveMetric).filter(CognitiveMetric.session_id == sess.id).order_by(CognitiveMetric.timestamp.asc()).all()
    att = db.query(AttentionMetric).filter(AttentionMetric.session_id == sess.id).order_by(AttentionMetric.timestamp.asc()).all()
    fat = db.query(FatigueMetric).filter(FatigueMetric.session_id == sess.id).order_by(FatigueMetric.timestamp.asc()).all()
    env = db.query(EnvironmentalCondition).filter(EnvironmentalCondition.session_id == sess.id).all()
    alerts = db.query(Alert).filter(Alert.session_id == sess.id).order_by(Alert.created_at.desc()).all()
    recs = db.query(Recommendation).filter(Recommendation.session_id == sess.id).all()

    pdf_bytes = generate_session_pdf_bytes(current_user, profile, sess, cog, att, fat, env, alerts, recs)
    filename = f"NYDRIX_AI_Report_{sess.session_code}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/{session_id}")
def delete_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sess = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.id == session_id, MonitoringSession.user_id == current_user.id)
        .first()
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    db.delete(sess)
    db.commit()
    return {"success": True, "deleted_session_id": session_id}
