"""Adaptive Safety Alert Engine with cooldowns, deduplication, and non-intervention safeguards."""

from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Tuple
from sqlalchemy.orm import Session

from app.db.models import Alert, Notification


SENSITIVITY_THRESHOLDS = {
    "low": {"moderate": 58.0, "high": 78.0, "fatigue": 70.0, "cooldown_sec": 45},
    "balanced": {"moderate": 48.0, "high": 70.0, "fatigue": 60.0, "cooldown_sec": 30},
    "high": {"moderate": 40.0, "high": 62.0, "fatigue": 50.0, "cooldown_sec": 20},
}


class AdaptiveAlertManager:
    """Evaluates live metrics and generates deduplicated safety alerts without ever controlling the vehicle."""

    def __init__(self) -> None:
        self._high_streak: Dict[int, int] = {}

    def evaluate_and_record(
        self,
        db: Session,
        session_id: int,
        user_id: int,
        workload_score: float,
        fatigue_score: float,
        prolonged_closure: bool,
        attention_score: float,
        is_reliable: bool,
        sensitivity: str = "balanced",
    ) -> Optional[Alert]:
        if not is_reliable:
            return None

        cfg = SENSITIVITY_THRESHOLDS.get(sensitivity, SENSITIVITY_THRESHOLDS["balanced"])
        now = datetime.now(timezone.utc)

        if workload_score >= cfg["high"]:
            self._high_streak[session_id] = self._high_streak.get(session_id, 0) + 1
        else:
            self._high_streak[session_id] = 0

        streak = self._high_streak.get(session_id, 0)

        candidate: Optional[Tuple[str, str, str, str, str]] = None
        if streak >= 5:
            candidate = (
                "PERSISTENT",
                "WORKLOAD",
                "Persistent Elevated Cognitive Load",
                "Sustained high cognitive demand detected. Consider pulling over at a safe location to rest.",
                f"Workload stayed >= {cfg['high']}% across {streak} consecutive intervals.",
            )
        elif prolonged_closure or fatigue_score >= cfg["fatigue"]:
            candidate = (
                "HIGH",
                "FATIGUE",
                "Elevated Fatigue Indicators",
                "Prolonged eye closure or elevated fatigue indicators observed. A safety break is recommended.",
                f"Fatigue indicator reached {fatigue_score}% (prolonged closure: {prolonged_closure}).",
            )
        elif workload_score >= cfg["high"]:
            candidate = (
                "HIGH",
                "WORKLOAD",
                "High Estimated Cognitive Workload",
                "Multiple behavioural and contextual indicators suggest high cognitive demand. Simplify cabin tasks.",
                f"Estimated workload {workload_score}% exceeded high threshold ({cfg['high']}%).",
            )
        elif attention_score < 52.0:
            candidate = (
                "MODERATE",
                "ATTENTION",
                "Off-Road Gaze Shift Observed",
                "Keep visual focus directed toward the forward roadway.",
                f"Estimated forward attention consistency dropped to {attention_score}%.",
            )
        elif workload_score >= cfg["moderate"]:
            candidate = (
                "MODERATE",
                "WORKLOAD",
                "Moderate Cognitive Workload Increase",
                "Estimated workload is rising gently; defer non-essential interactions.",
                f"Estimated workload {workload_score}% exceeded moderate threshold ({cfg['moderate']}%).",
            )

        if not candidate:
            return None

        level, category, title, message, explanation = candidate

        # Cooldown & duplicate suppression
        cooldown_cutoff = now - timedelta(seconds=cfg["cooldown_sec"])
        recent_same = (
            db.query(Alert)
            .filter(
                Alert.session_id == session_id,
                Alert.category == category,
                Alert.level == level,
                Alert.created_at >= cooldown_cutoff,
            )
            .first()
        )
        if recent_same:
            return None

        alert = Alert(
            session_id=session_id,
            user_id=user_id,
            level=level,
            category=category,
            title=title,
            message=message,
            explanation=explanation,
        )
        db.add(alert)
        db.add(
            Notification(
                user_id=user_id,
                category="safety_warning" if level in ("HIGH", "PERSISTENT") else "workload_change",
                severity=level,
                title=title,
                message=message,
            )
        )
        db.flush()
        return alert


_alert_manager = AdaptiveAlertManager()


def get_alert_manager() -> AdaptiveAlertManager:
    return _alert_manager
