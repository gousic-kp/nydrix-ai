"""NYDRIX Intelligence — Grounded Conversational AI Companion."""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.ai.predictive_engine import analyze_overload_risk
from app.db.models import (
    Alert,
    AttentionMetric,
    CognitiveMetric,
    DriverBaseline,
    FatigueMetric,
    MonitoringSession,
    User,
)


SUGGESTED_QUESTIONS = [
    "What is my current cognitive load?",
    "Why did I receive this alert?",
    "Explain my previous session.",
    "What are my attention patterns?",
    "How can I reduce distractions?",
    "When should I consider taking a break?",
    "Compare my last two sessions.",
]


def answer_companion_query(
    db: Session,
    user: User,
    question: str,
    session_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Generate a factual, database-grounded answer without fabricating metrics or claiming emotions."""
    q = question.strip().lower()

    # Fetch user's sessions (most recent first)
    sessions = (
        db.query(MonitoringSession)
        .filter(MonitoringSession.user_id == user.id)
        .order_by(MonitoringSession.started_at.desc())
        .limit(10)
        .all()
    )

    target_session: Optional[MonitoringSession] = None
    if session_id:
        target_session = (
            db.query(MonitoringSession)
            .filter(MonitoringSession.id == session_id, MonitoringSession.user_id == user.id)
            .first()
        )
    if not target_session and sessions:
        target_session = sessions[0]

    baseline = (
        db.query(DriverBaseline)
        .filter(DriverBaseline.user_id == user.id, DriverBaseline.is_active == True)
        .order_by(DriverBaseline.calibrated_at.desc())
        .first()
    )

    latest_alerts = (
        db.query(Alert)
        .filter(Alert.user_id == user.id)
        .order_by(Alert.created_at.desc())
        .limit(5)
        .all()
    )

    data_sources_used: List[str] = []

    if not sessions:
        return {
            "answer": (
                "I do not have any recorded monitoring sessions in your account yet, so I cannot report reliable "
                "cognitive workload, alert explanations, or session comparisons. Start a Live Monitoring session "
                "or run a calibration to begin collecting observable metrics."
            ),
            "grounded": True,
            "data_available": False,
            "data_sources_used": [],
            "suggested_questions": SUGGESTED_QUESTIONS,
        }

    # Gather metrics for target session
    cog_metrics = (
        db.query(CognitiveMetric)
        .filter(CognitiveMetric.session_id == target_session.id)
        .order_by(CognitiveMetric.timestamp.asc())
        .all()
    )
    att_metrics = (
        db.query(AttentionMetric)
        .filter(AttentionMetric.session_id == target_session.id)
        .order_by(AttentionMetric.timestamp.asc())
        .all()
    )
    fat_metrics = (
        db.query(FatigueMetric)
        .filter(FatigueMetric.session_id == target_session.id)
        .order_by(FatigueMetric.timestamp.asc())
        .all()
    )

    session_tag = (
        f"[DEMO SAMPLE]" if target_session.session_type == "DEMO_SAMPLE" else f"[{target_session.session_type}]"
    )

    if "compare" in q or "last two" in q:
        if len(sessions) < 2:
            answer = (
                f"Only one session ({target_session.session_code}) is stored for your account, so a two-session "
                "comparison is not available yet. Complete another monitoring session to compare trends."
            )
            data_sources_used = ["monitoring_sessions"]
        else:
            s1, s2 = sessions[0], sessions[1]
            w1 = s1.avg_workload or 0.0
            w2 = s2.avg_workload or 0.0
            diff = round(w1 - w2, 1)
            direction = "higher" if diff > 0 else ("lower" if diff < 0 else "identical")
            answer = (
                f"Comparing your latest session {s1.session_code} ({s1.session_type}) against {s2.session_code} ({s2.session_type}): "
                f"Average estimated workload was {w1:.1f}% vs {w2:.1f}% ({abs(diff):.1f}% {direction}). "
                f"Peak workload was {(s1.peak_workload or 0):.1f}% vs {(s2.peak_workload or 0):.1f}%, "
                f"attention consistency averaged {(s1.avg_attention_score or 0):.1f}% vs {(s2.avg_attention_score or 0):.1f}%, "
                f"and alerts totaled {s1.alert_count} vs {s2.alert_count}."
            )
            data_sources_used = ["monitoring_sessions"]

    elif "alert" in q or "warning" in q or "why" in q:
        if not latest_alerts:
            answer = (
                "No safety alerts have been recorded in your recent sessions. The Adaptive Safety Alert Engine remains "
                "silent during LOW workload and normal attention intervals."
            )
            data_sources_used = ["alerts"]
        else:
            a = latest_alerts[0]
            answer = (
                f"Your most recent alert was '{a.title}' (level: {a.level}, category: {a.category}). "
                f"Message: {a.message} "
                f"Trigger explanation: {a.explanation or 'Generated from elevated behavioural/contextual indicators.'}"
            )
            data_sources_used = ["alerts"]

    elif "attention" in q or "gaze" in q or "zone" in q:
        if not att_metrics:
            answer = (
                f"Session {target_session.session_code} does not have enough gaze/head-direction samples yet "
                "to summarize estimated visual attention patterns."
            )
        else:
            zone_counts: Dict[str, int] = {}
            for m in att_metrics:
                zone_counts[m.attention_zone] = zone_counts.get(m.attention_zone, 0) + 1
            total = len(att_metrics)
            forward_pct = round((zone_counts.get("FORWARD", 0) / total) * 100.0, 1)
            avg_att = round(sum(m.attention_score for m in att_metrics) / total, 1)
            breakdown = ", ".join(f"{z}: {round((c / total) * 100.0, 1)}%" for z, c in zone_counts.items())
            answer = (
                f"In session {target_session.session_code} {session_tag}, average estimated attention consistency was {avg_att}% "
                f"with {forward_pct}% estimated forward-zone gaze alignment ({breakdown}). "
                "Note: These reflect estimated visual gaze/head directions, not verified road awareness."
            )
            data_sources_used = ["attention_metrics", "monitoring_sessions"]

    elif "break" in q or "fatigue" in q or "rest" in q or "tired" in q:
        if not fat_metrics:
            answer = (
                "No fatigue-related eye closure samples are available for the selected session yet. "
                "General safety practice recommends taking a break every 2 hours or whenever prolonged eye closures occur."
            )
        else:
            latest_f = fat_metrics[-1]
            prolonged = sum(1 for f in fat_metrics if f.prolonged_closure_event)
            avg_f = round(sum(f.fatigue_score for f in fat_metrics) / len(fat_metrics), 1)
            advice = (
                "You have elevated fatigue indicators or prolonged eye closures—consider stopping at a safe location soon."
                if avg_f >= 50.0 or prolonged > 0
                else "Observed fatigue indicators remain moderate/normal; plan a proactive rest break on longer drives."
            )
            answer = (
                f"In session {target_session.session_code} {session_tag}, average fatigue indicator was {avg_f}% "
                f"(latest level: {latest_f.fatigue_level}, prolonged closure events: {prolonged}). {advice} "
                "(Note: Non-diagnostic indicator only.)"
            )
            data_sources_used = ["fatigue_metrics", "monitoring_sessions"]

    elif "distract" in q or "reduce" in q or "recommend" in q:
        avg_w = target_session.avg_workload or 0.0
        answer = (
            f"Based on session {target_session.session_code} {session_tag} (avg workload {avg_w:.1f}%): "
            "1) Enable Focus Mode to hide non-critical interface panels when estimated workload rises above your threshold; "
            "2) Pre-set navigation before driving in heavy traffic or rain; "
            "3) Recalibrate your personal cognitive baseline if lighting or seating position changed."
        )
        data_sources_used = ["monitoring_sessions", "driver_baselines"]

    elif "previous session" in q or "explain" in q or "summary" in q:
        dur_min = round((target_session.duration_seconds or 0) / 60.0, 1)
        answer = (
            f"Session {target_session.session_code} {session_tag} lasted {dur_min} minutes under "
            f"'{target_session.environmental_summary or 'Standard conditions'}'. "
            f"Average estimated workload was {(target_session.avg_workload or 0):.1f}% (peak {(target_session.peak_workload or 0):.1f}%), "
            f"average attention consistency {(target_session.avg_attention_score or 0):.1f}%, "
            f"average blink rate {(target_session.avg_blink_rate or 0):.1f} bpm, and {target_session.alert_count} alert(s) were generated."
        )
        data_sources_used = ["monitoring_sessions"]

    else:
        # Current cognitive load / predictive trend default
        if not cog_metrics:
            answer = (
                f"Session {target_session.session_code} is active/stored, but no reliable cognitive metric frames "
                "have been recorded yet. Ensure your webcam sees your face clearly in good lighting."
            )
            data_sources_used = ["monitoring_sessions"]
        else:
            latest_c = cog_metrics[-1]
            pred = analyze_overload_risk(
                [m.workload_score for m in cog_metrics],
                [m.attention_score for m in att_metrics],
            )
            baseline_note = (
                f"calibrated against your personal baseline (quality {int(baseline.calibration_quality * 100)}%)"
                if baseline
                else "using normative prototype reference (personal calibration recommended)"
            )
            answer = (
                f"Latest experimental workload estimate for {target_session.session_code} {session_tag}: "
                f"{latest_c.workload_score:.1f}% ({latest_c.classification}), confidence {int(latest_c.confidence * 100)}%, "
                f"{baseline_note}. Recent trend is {pred['trend_direction']} with short-term risk rated {pred['risk_category']}. "
                "Remember: this is an indirect behavioural estimate, not an objective psychological measurement."
            )
            data_sources_used = ["cognitive_metrics", "attention_metrics", "driver_baselines"]

    return {
        "answer": answer,
        "grounded": True,
        "data_available": True,
        "session_code": target_session.session_code,
        "session_type": target_session.session_type,
        "data_sources_used": data_sources_used,
        "suggested_questions": SUGGESTED_QUESTIONS,
    }
