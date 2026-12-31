"""Rolling behavioural feature extraction over observed CV frames."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, asdict
import time
from typing import Deque, Dict, Any, Optional
import numpy as np

from app.cv.face_landmarker import FrameObservation


@dataclass
class BehaviouralFeatures:
    blink_frequency_bpm: float
    mean_ear: float
    eye_closure_ratio: float  # PERCLOS in 0..1
    eye_closure_duration_ms: float
    prolonged_closure_event: bool
    gaze_change_rate: float
    gaze_variance: float
    head_movement_rate: float
    head_nod_detected: bool
    facial_movement_index: float
    attention_consistency: float  # 0..100
    forward_attention_ratio: float
    window_sample_count: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SessionFeatureExtractor:
    """Maintains a sliding window of FrameObservations for a live monitoring session."""

    def __init__(self, window_seconds: float = 20.0) -> None:
        self.window_seconds = window_seconds
        self._frames: Deque[tuple[float, FrameObservation]] = deque(maxlen=400)
        self._blink_timestamps: Deque[float] = deque(maxlen=120)
        self._prev_eye_closed = False
        self._closure_start_ts: Optional[float] = None
        self._current_closure_ms = 0.0
        self._last_zone: Optional[str] = None
        self._zone_changes: Deque[float] = deque(maxlen=120)

    def push(self, obs: FrameObservation, now_ts: Optional[float] = None) -> BehaviouralFeatures:
        now = now_ts if now_ts is not None else time.time()
        self._frames.append((now, obs))

        cutoff = now - self.window_seconds
        while self._frames and self._frames[0][0] < cutoff:
            self._frames.popleft()
        while self._blink_timestamps and self._blink_timestamps[0] < (now - 60.0):
            self._blink_timestamps.popleft()
        while self._zone_changes and self._zone_changes[0] < cutoff:
            self._zone_changes.popleft()

        if obs.is_reliable:
            if obs.is_eye_closed:
                if not self._prev_eye_closed:
                    self._closure_start_ts = now
                self._current_closure_ms = (now - (self._closure_start_ts or now)) * 1000.0
            else:
                if self._prev_eye_closed and self._current_closure_ms < 650.0:
                    self._blink_timestamps.append(now)
                self._closure_start_ts = None
                self._current_closure_ms = 0.0
            self._prev_eye_closed = obs.is_eye_closed

            if self._last_zone is not None and obs.attention_zone != self._last_zone:
                self._zone_changes.append(now)
            self._last_zone = obs.attention_zone

        reliable_frames = [f for _, f in self._frames if f.is_reliable]
        if not reliable_frames:
            return BehaviouralFeatures(
                blink_frequency_bpm=0.0,
                mean_ear=0.0,
                eye_closure_ratio=0.0,
                eye_closure_duration_ms=0.0,
                prolonged_closure_event=False,
                gaze_change_rate=0.0,
                gaze_variance=0.0,
                head_movement_rate=0.0,
                head_nod_detected=False,
                facial_movement_index=0.0,
                attention_consistency=0.0,
                forward_attention_ratio=0.0,
                window_sample_count=0,
            )

        elapsed_min = max(0.25, min(1.0, (now - self._frames[0][0]) / 60.0)) if len(self._frames) > 1 else 0.25
        blink_bpm = len(self._blink_timestamps) / elapsed_min

        ears = [f.mean_ear for f in reliable_frames]
        closed_count = sum(1 for f in reliable_frames if f.is_eye_closed)
        perclos = closed_count / len(reliable_frames)

        gaze_vecs = np.array([[f.gaze_x, f.gaze_y] for f in reliable_frames])
        gaze_var = float(np.mean(np.var(gaze_vecs, axis=0))) if len(reliable_frames) > 1 else 0.0

        yaws = np.array([f.head_yaw for f in reliable_frames])
        pitches = np.array([f.head_pitch for f in reliable_frames])
        if len(reliable_frames) > 1:
            head_deltas = np.abs(np.diff(yaws)) + np.abs(np.diff(pitches))
            head_rate = float(np.mean(head_deltas)) / 15.0  # normalized motion
            head_nod = bool(np.min(pitches) < -18.0 and (np.max(pitches) - np.min(pitches)) > 14.0)
        else:
            head_rate = 0.0
            head_nod = False

        gaze_change_rate = len(self._zone_changes) / max(1.0, self.window_seconds)
        facial_idx = float(np.mean([f.facial_activity for f in reliable_frames]))
        forward_ratio = sum(1 for f in reliable_frames if f.attention_zone == "FORWARD") / len(reliable_frames)
        attention_consistency = float(np.clip(forward_ratio * 100.0 - gaze_change_rate * 22.0, 0.0, 100.0))

        return BehaviouralFeatures(
            blink_frequency_bpm=round(blink_bpm, 2),
            mean_ear=round(float(np.mean(ears)), 4),
            eye_closure_ratio=round(perclos, 4),
            eye_closure_duration_ms=round(self._current_closure_ms, 1),
            prolonged_closure_event=self._current_closure_ms >= 420.0,
            gaze_change_rate=round(gaze_change_rate, 3),
            gaze_variance=round(gaze_var, 4),
            head_movement_rate=round(head_rate, 4),
            head_nod_detected=head_nod,
            facial_movement_index=round(facial_idx, 4),
            attention_consistency=round(attention_consistency, 1),
            forward_attention_ratio=round(forward_ratio, 3),
            window_sample_count=len(reliable_frames),
        )
