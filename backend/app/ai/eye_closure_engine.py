"""Real-time Continuous Eye Closure Monitor (2s Attention, 5s Warning, 10s Critical)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, asdict
import time
from typing import Any, Deque, Dict, Optional

from app.cv.face_landmarker import FrameObservation


ATTENTION_MSG = "Attention: Your eyes appear to be closed. Please remain alert."
WARNING_MSG = "Warning: Prolonged eye closure detected. Please check your alertness."
CRITICAL_MSG = "CRITICAL WARNING: Your eyes have remained closed for 10 seconds. Please stop driving safely as soon as possible."

ATTENTION_THRESHOLD_SEC = 2.0
WARNING_THRESHOLD_SEC = 5.0
CRITICAL_THRESHOLD_SEC = 10.0


@dataclass
class EyeMonitoringState:
    eye_state: str  # OPEN | CLOSED | BLINKING | UNCERTAIN
    left_eye_state: str  # OPEN | CLOSED | UNCERTAIN
    right_eye_state: str  # OPEN | CLOSED | UNCERTAIN
    left_eye_openness: float
    right_eye_openness: float
    left_ear: float
    right_ear: float
    mean_ear: float
    ear_threshold: float
    blink_count: int
    blink_frequency_bpm: float
    continuous_closure_seconds: float
    timer_paused: bool
    warning_level: str  # NORMAL | ATTENTION | WARNING | CRITICAL
    warning_color: str  # green | yellow | orange | red
    warning_message: Optional[str]
    newly_triggered_level: Optional[str]  # Emitted once per escalation step
    newly_triggered_event_type: Optional[str]
    tracking_available: bool
    face_detected: bool
    status_message: str
    tracking_confidence: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class EyeClosureMonitor:
    """
    Tracks continuous bilateral eye closure with hysteresis, blink discrimination,
    pause-on-unreliable-tracking, and 2s / 5s / 10s escalating warnings.
    """

    def __init__(self, ear_threshold: float = 0.21) -> None:
        self.ear_threshold = float(ear_threshold)
        self._start_ts: Optional[float] = None
        self._last_reliable_ts: Optional[float] = None
        self._last_closed_duration_sec: float = 0.0
        self._closed_since_ts: Optional[float] = None
        self._paused_at_ts: Optional[float] = None
        self._accumulated_pause_sec: float = 0.0
        self._prev_both_closed: bool = False
        self._blink_count: int = 0
        self._blink_timestamps: Deque[float] = deque(maxlen=150)
        self._last_emitted_level: str = "NORMAL"

    def set_ear_threshold(self, threshold: float) -> None:
        self.ear_threshold = max(0.14, min(0.28, float(threshold)))

    def reset_timer(self) -> None:
        self._closed_since_ts = None
        self._paused_at_ts = None
        self._accumulated_pause_sec = 0.0
        self._last_closed_duration_sec = 0.0
        self._prev_both_closed = False
        self._last_emitted_level = "NORMAL"

    def update(self, obs: FrameObservation, now_ts: Optional[float] = None) -> EyeMonitoringState:
        now = now_ts if now_ts is not None else time.time()
        if self._start_ts is None:
            self._start_ts = now

        while self._blink_timestamps and self._blink_timestamps[0] < (now - 60.0):
            self._blink_timestamps.popleft()

        # CRITICAL SAFETY RULE: Missing face or unreliable eye landmarks MUST pause the timer
        # and NEVER advance closure duration or trigger false critical alerts.
        if not obs.face_detected or not obs.eye_landmarks_available or not obs.is_reliable:
            if self._closed_since_ts is not None and self._paused_at_ts is None:
                self._paused_at_ts = self._last_reliable_ts if self._last_reliable_ts is not None else now

            held_duration = self._last_closed_duration_sec if self._closed_since_ts is not None else 0.0

            status_msg = (
                "Face not detected. Please adjust your position in front of the camera."
                if not obs.face_detected
                else "Eye tracking unavailable. Please check camera visibility and lighting."
            )

            return EyeMonitoringState(
                eye_state="UNCERTAIN",
                left_eye_state="UNCERTAIN",
                right_eye_state="UNCERTAIN",
                left_eye_openness=0.0,
                right_eye_openness=0.0,
                left_ear=0.0,
                right_ear=0.0,
                mean_ear=0.0,
                ear_threshold=round(self.ear_threshold, 3),
                blink_count=self._blink_count,
                blink_frequency_bpm=self._calc_blink_bpm(now),
                continuous_closure_seconds=round(held_duration, 2),
                timer_paused=True,
                warning_level="NORMAL",
                warning_color="yellow",
                warning_message=None,
                newly_triggered_level=None,
                newly_triggered_event_type=None,
                tracking_available=False,
                face_detected=obs.face_detected,
                status_message=status_msg,
                tracking_confidence=obs.tracking_confidence,
            )

        # Resume from pause cleanly by subtracting paused wall-clock gap
        if self._paused_at_ts is not None:
            self._accumulated_pause_sec += max(0.0, now - self._paused_at_ts)
            self._paused_at_ts = None

        # Hysteresis prevents jitter around threshold
        close_thresh = self.ear_threshold
        reopen_thresh = self.ear_threshold + 0.015

        left_closed = obs.left_ear < (close_thresh if not self._prev_both_closed else reopen_thresh)
        right_closed = obs.right_ear < (close_thresh if not self._prev_both_closed else reopen_thresh)
        both_closed = left_closed and right_closed

        left_eye_state = "CLOSED" if left_closed else "OPEN"
        right_eye_state = "CLOSED" if right_closed else "OPEN"

        newly_triggered_level: Optional[str] = None
        newly_triggered_event_type: Optional[str] = None

        if both_closed:
            if not self._prev_both_closed:
                self._closed_since_ts = now
                self._accumulated_pause_sec = 0.0
                self._last_emitted_level = "NORMAL"

            continuous_sec = max(0.0, now - (self._closed_since_ts or now) - self._accumulated_pause_sec)
            eye_state = "BLINKING" if continuous_sec < 0.45 else "CLOSED"
        else:
            # Eyes reopened: count normal blink if short closure, then RESET continuous timer
            if self._prev_both_closed and self._closed_since_ts is not None:
                prev_dur = max(0.0, now - self._closed_since_ts - self._accumulated_pause_sec)
                if 0.04 <= prev_dur <= 0.65:
                    self._blink_count += 1
                    self._blink_timestamps.append(now)

            self._closed_since_ts = None
            self._accumulated_pause_sec = 0.0
            self._last_emitted_level = "NORMAL"
            continuous_sec = 0.0
            eye_state = "OPEN"

        self._prev_both_closed = both_closed
        self._last_reliable_ts = now
        self._last_closed_duration_sec = continuous_sec

        # Determine escalating warning level from continuous_sec
        if continuous_sec >= CRITICAL_THRESHOLD_SEC:
            warning_level = "CRITICAL"
            warning_color = "red"
            warning_message = CRITICAL_MSG
            event_type = "CRITICAL_10S"
        elif continuous_sec >= WARNING_THRESHOLD_SEC:
            warning_level = "WARNING"
            warning_color = "orange"
            warning_message = WARNING_MSG
            event_type = "WARNING_5S"
        elif continuous_sec >= ATTENTION_THRESHOLD_SEC:
            warning_level = "ATTENTION"
            warning_color = "yellow"
            warning_message = ATTENTION_MSG
            event_type = "ATTENTION_2S"
        else:
            warning_level = "NORMAL"
            warning_color = "green"
            warning_message = None
            event_type = None

        level_rank = {"NORMAL": 0, "ATTENTION": 1, "WARNING": 2, "CRITICAL": 3}
        if level_rank[warning_level] > level_rank[self._last_emitted_level]:
            newly_triggered_level = warning_level
            newly_triggered_event_type = event_type
            self._last_emitted_level = warning_level

        return EyeMonitoringState(
            eye_state=eye_state,
            left_eye_state=left_eye_state,
            right_eye_state=right_eye_state,
            left_eye_openness=obs.left_eye_openness,
            right_eye_openness=obs.right_eye_openness,
            left_ear=obs.left_ear,
            right_ear=obs.right_ear,
            mean_ear=obs.mean_ear,
            ear_threshold=round(self.ear_threshold, 3),
            blink_count=self._blink_count,
            blink_frequency_bpm=self._calc_blink_bpm(now),
            continuous_closure_seconds=round(continuous_sec, 2),
            timer_paused=False,
            warning_level=warning_level,
            warning_color=warning_color,
            warning_message=warning_message,
            newly_triggered_level=newly_triggered_level,
            newly_triggered_event_type=newly_triggered_event_type,
            tracking_available=True,
            face_detected=True,
            status_message="Tracking normally" if warning_level == "NORMAL" else warning_message,
            tracking_confidence=obs.tracking_confidence,
        )

    def _calc_blink_bpm(self, now: float) -> float:
        elapsed_min = max(0.25, min(1.0, (now - (self._start_ts or now)) / 60.0))
        return round(len(self._blink_timestamps) / elapsed_min, 1)
