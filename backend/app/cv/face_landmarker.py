"""OpenCV + MediaPipe FaceLandmarker computer vision pipeline for 8-region face & real-time eye tracking."""

from __future__ import annotations

import base64
from dataclasses import dataclass, asdict
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np

try:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision

    MEDIAPIPE_AVAILABLE = True
except Exception:
    MEDIAPIPE_AVAILABLE = False


_BACKEND_MODEL = Path(__file__).resolve().parents[2] / "models" / "face_landmarker.task"
_ROOT_MODEL_DATA = Path(__file__).resolve().parents[3] / "model_data" / "face_landmarker.task"
MODEL_PATH = _ROOT_MODEL_DATA if _ROOT_MODEL_DATA.exists() else _BACKEND_MODEL

# MediaPipe 478-landmark indices across 8 facial regions (anatomical subject left/right)
LEFT_EYE_IDX = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_IDX = [33, 160, 158, 133, 153, 144]
LEFT_BROW_IDX = [336, 296, 334, 293, 300]
RIGHT_BROW_IDX = [70, 63, 105, 66, 107]
NOSE_IDX = [1, 4, 5, 195, 197, 6]
MOUTH_IDX = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 13, 14]
FACE_OUTLINE_IDX = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
LEFT_IRIS_IDX = [473, 474, 475, 476, 477]
RIGHT_IRIS_IDX = [468, 469, 470, 471, 472]
POSE_LANDMARK_IDX = [1, 152, 33, 263, 61, 291]

MODEL_3D_POINTS = np.array(
    [
        (0.0, 0.0, 0.0),          # Nose tip
        (0.0, -330.0, -65.0),     # Chin
        (-225.0, 170.0, -135.0),  # Right eye outer corner (33, image-left)
        (225.0, 170.0, -135.0),   # Left eye outer corner (263, image-right)
        (-150.0, -150.0, -125.0), # Right mouth corner (61, image-left)
        (150.0, -150.0, -125.0),  # Left mouth corner (291, image-right)
    ],
    dtype=np.float64,
)


@dataclass
class FrameObservation:
    timestamp_ms: int
    camera_connected: bool
    model_available: bool
    face_detected: bool
    eye_landmarks_available: bool
    tracking_active: bool
    is_reliable: bool
    unreliable_reason: Optional[str]
    lighting_quality: str  # GOOD | LOW_LIGHT | TOO_DARK | OVEREXPOSED
    lighting_score: float
    tracking_confidence: float
    left_ear: float
    right_ear: float
    mean_ear: float
    left_eye_openness: float  # 0..100%
    right_eye_openness: float  # 0..100%
    is_eye_closed: bool
    left_eye_closed: bool
    right_eye_closed: bool
    gaze_x: float
    gaze_y: float
    head_yaw: float
    head_pitch: float
    head_roll: float
    attention_zone: str  # FORWARD | LEFT | RIGHT | DOWNWARD | UNKNOWN
    facial_activity: float
    face_bbox: Optional[Dict[str, float]] = None
    key_landmarks: Optional[List[Dict[str, float]]] = None
    region_landmarks: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def compute_ear(pts: np.ndarray) -> float:
    """Compute Eye Aspect Ratio from 6 (x, y) eye contour landmarks."""
    p1, p2, p3, p4, p5, p6 = pts
    v1 = np.linalg.norm(p2 - p6)
    v2 = np.linalg.norm(p3 - p5)
    h = np.linalg.norm(p1 - p4)
    if h < 1e-6:
        return 0.0
    return float((v1 + v2) / (2.0 * h))


def decode_base64_frame(image_base64: str) -> Optional[np.ndarray]:
    """Decode a base64 JPEG/PNG data URI or raw base64 string into a BGR OpenCV image."""
    if not image_base64:
        return None
    payload = image_base64.split(",", 1)[1] if "," in image_base64 else image_base64
    try:
        raw = base64.b64decode(payload)
        arr = np.frombuffer(raw, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return frame
    except Exception:
        return None


def assess_lighting(gray: np.ndarray) -> Tuple[str, float]:
    """Evaluate frame brightness and contrast for reliable landmark detection."""
    mean_lum = float(np.mean(gray))
    std_lum = float(np.std(gray))
    if mean_lum < 26.0:
        return "TOO_DARK", round(max(0.0, mean_lum / 128.0), 3)
    if mean_lum < 55.0:
        return "LOW_LIGHT", round(min(1.0, (mean_lum / 128.0) * 0.85 + (std_lum / 80.0) * 0.15), 3)
    if mean_lum > 235.0 and std_lum < 22.0:
        return "OVEREXPOSED", 0.32
    score = min(1.0, max(0.32, 0.65 + (std_lum / 120.0) * 0.35))
    return "GOOD", round(score, 3)


def classify_attention_zone(gaze_x: float, gaze_y: float, yaw: float, pitch: float) -> str:
    """Estimate visual attention zone from combined head pose and iris offset."""
    combined_x = gaze_x * 0.45 + (yaw / 35.0) * 0.55
    combined_y = gaze_y * 0.45 + (pitch / 30.0) * 0.55
    if combined_y < -0.34 or pitch < -14.0:
        return "DOWNWARD"
    if combined_x < -0.30 or yaw < -16.0:
        return "LEFT"
    if combined_x > 0.30 or yaw > 16.0:
        return "RIGHT"
    return "FORWARD"


def _extract_region_points(lms: Any, indices: List[int]) -> List[Dict[str, float]]:
    return [
        {"x": round(float(lms[idx].x), 4), "y": round(float(lms[idx].y), 4)}
        for idx in indices
        if idx < len(lms)
    ]


class DriverVisionAnalyzer:
    """Thread-safe MediaPipe FaceLandmarker + OpenCV frame analyzer."""

    def __init__(self, model_path: Path = MODEL_PATH) -> None:
        self._lock = threading.Lock()
        self.model_path = model_path
        self._landmarker = None
        self.model_available = False
        self.init_error: Optional[str] = None
        self._init_landmarker()

    def _init_landmarker(self) -> None:
        if not MEDIAPIPE_AVAILABLE:
            self.init_error = "MediaPipe library unavailable"
            return
        if not self.model_path.exists():
            self.init_error = f"FaceLandmarker model missing at {self.model_path.name}"
            return
        try:
            base_options = mp_python.BaseOptions(model_asset_path=str(self.model_path))
            options = mp_vision.FaceLandmarkerOptions(
                base_options=base_options,
                running_mode=mp_vision.RunningMode.IMAGE,
                num_faces=1,
                min_face_detection_confidence=0.35,
                min_face_presence_confidence=0.35,
                min_tracking_confidence=0.35,
                output_face_blendshapes=False,
                output_facial_transformation_matrixes=False,
            )
            self._landmarker = mp_vision.FaceLandmarker.create_from_options(options)
            self.model_available = True
            self.init_error = None
        except Exception as exc:
            self.model_available = False
            self.init_error = f"Failed to initialize FaceLandmarker: {exc}"

    def health_status(self) -> Dict[str, Any]:
        return {
            "mediapipe_installed": MEDIAPIPE_AVAILABLE,
            "model_file_exists": self.model_path.exists(),
            "model_available": self.model_available,
            "init_error": self.init_error,
        }

    def analyze_frame(
        self,
        frame_bgr: Optional[np.ndarray],
        timestamp_ms: int = 0,
        ear_threshold: float = 0.21,
        baseline_ear: float = 0.30,
    ) -> FrameObservation:
        if frame_bgr is None or frame_bgr.size == 0:
            return FrameObservation(
                timestamp_ms=timestamp_ms,
                camera_connected=False,
                model_available=self.model_available,
                face_detected=False,
                eye_landmarks_available=False,
                tracking_active=False,
                is_reliable=False,
                unreliable_reason="Camera disconnected or unreadable frame.",
                lighting_quality="TOO_DARK",
                lighting_score=0.0,
                tracking_confidence=0.0,
                left_ear=0.0,
                right_ear=0.0,
                mean_ear=0.0,
                left_eye_openness=0.0,
                right_eye_openness=0.0,
                is_eye_closed=False,
                left_eye_closed=False,
                right_eye_closed=False,
                gaze_x=0.0,
                gaze_y=0.0,
                head_yaw=0.0,
                head_pitch=0.0,
                head_roll=0.0,
                attention_zone="UNKNOWN",
                facial_activity=0.0,
            )

        h, w = frame_bgr.shape[:2]
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        lighting_quality, lighting_score = assess_lighting(gray)

        # Mild CLAHE contrast enhancement for dim indoor lighting (raw gray is still used for lighting metrics)
        detect_bgr = frame_bgr
        if float(np.mean(gray)) < 95.0 and lighting_quality != "TOO_DARK":
            lab = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2LAB)
            l_ch, a_ch, b_ch = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            l_eq = clahe.apply(l_ch)
            detect_bgr = cv2.cvtColor(cv2.merge((l_eq, a_ch, b_ch)), cv2.COLOR_LAB2BGR)

        if not self.model_available or self._landmarker is None:
            return FrameObservation(
                timestamp_ms=timestamp_ms,
                camera_connected=True,
                model_available=False,
                face_detected=False,
                eye_landmarks_available=False,
                tracking_active=False,
                is_reliable=False,
                unreliable_reason=self.init_error or "AI face landmark model unavailable",
                lighting_quality=lighting_quality,
                lighting_score=lighting_score,
                tracking_confidence=0.0,
                left_ear=0.0,
                right_ear=0.0,
                mean_ear=0.0,
                left_eye_openness=0.0,
                right_eye_openness=0.0,
                is_eye_closed=False,
                left_eye_closed=False,
                right_eye_closed=False,
                gaze_x=0.0,
                gaze_y=0.0,
                head_yaw=0.0,
                head_pitch=0.0,
                head_roll=0.0,
                attention_zone="UNKNOWN",
                facial_activity=0.0,
            )

        rgb = np.ascontiguousarray(cv2.cvtColor(detect_bgr, cv2.COLOR_BGR2RGB))
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        with self._lock:
            result = self._landmarker.detect(mp_image)

        if not result.face_landmarks:
            return FrameObservation(
                timestamp_ms=timestamp_ms,
                camera_connected=True,
                model_available=True,
                face_detected=False,
                eye_landmarks_available=False,
                tracking_active=False,
                is_reliable=False,
                unreliable_reason="Face not detected. Please adjust your position in front of the camera.",
                lighting_quality=lighting_quality,
                lighting_score=lighting_score,
                tracking_confidence=0.0,
                left_ear=0.0,
                right_ear=0.0,
                mean_ear=0.0,
                left_eye_openness=0.0,
                right_eye_openness=0.0,
                is_eye_closed=False,
                left_eye_closed=False,
                right_eye_closed=False,
                gaze_x=0.0,
                gaze_y=0.0,
                head_yaw=0.0,
                head_pitch=0.0,
                head_roll=0.0,
                attention_zone="UNKNOWN",
                facial_activity=0.0,
            )

        lms = result.face_landmarks[0]
        coords = np.array([[lm.x * w, lm.y * h] for lm in lms], dtype=np.float64)

        xs = [lm.x for lm in lms]
        ys = [lm.y for lm in lms]
        min_x, max_x = float(min(xs)), float(max(xs))
        min_y, max_y = float(min(ys)), float(max(ys))
        bbox = {
            "x": round(min_x, 4),
            "y": round(min_y, 4),
            "w": round(max_x - min_x, 4),
            "h": round(max_y - min_y, 4),
        }

        l_pts = coords[LEFT_EYE_IDX]
        r_pts = coords[RIGHT_EYE_IDX]
        l_width = float(np.linalg.norm(l_pts[0] - l_pts[3]))
        r_width = float(np.linalg.norm(r_pts[0] - r_pts[3]))
        eyes_in_frame = all(
            0.01 <= lms[idx].x <= 0.99 and 0.01 <= lms[idx].y <= 0.99
            for idx in (LEFT_EYE_IDX + RIGHT_EYE_IDX)
        )
        eye_landmarks_available = (
            l_width >= 4.0
            and r_width >= 4.0
            and eyes_in_frame
            and lighting_quality != "TOO_DARK"
        )

        left_ear = compute_ear(l_pts) if eye_landmarks_available else 0.0
        right_ear = compute_ear(r_pts) if eye_landmarks_available else 0.0
        mean_ear = (left_ear + right_ear) / 2.0 if eye_landmarks_available else 0.0

        open_ref = max(0.24, baseline_ear)
        closed_floor = max(0.08, ear_threshold * 0.65)
        span = max(0.05, open_ref - closed_floor)
        left_openness = round(float(np.clip(((left_ear - closed_floor) / span) * 100.0, 0.0, 100.0)), 1) if eye_landmarks_available else 0.0
        right_openness = round(float(np.clip(((right_ear - closed_floor) / span) * 100.0, 0.0, 100.0)), 1) if eye_landmarks_available else 0.0

        left_closed = bool(eye_landmarks_available and left_ear < ear_threshold)
        right_closed = bool(eye_landmarks_available and right_ear < ear_threshold)
        is_eye_closed = bool(left_closed and right_closed)

        gaze_x, gaze_y = self._estimate_gaze(coords) if eye_landmarks_available else (0.0, 0.0)
        yaw, pitch, roll = self._estimate_head_pose(coords, w, h)

        inter_ocular = max(1.0, float(np.linalg.norm(coords[33] - coords[263])))
        mouth_gap = float(np.linalg.norm(coords[13] - coords[14])) / inter_ocular
        brow_lift = float(np.linalg.norm(coords[105] - coords[159])) / inter_ocular
        facial_activity = round(min(1.0, mouth_gap * 1.4 + abs(brow_lift - 0.16) * 2.0), 4)

        face_size_factor = min(1.0, max(0.25, (bbox["w"] * bbox["h"]) / 0.04))
        tracking_confidence = round(min(0.99, lighting_score * 0.55 + face_size_factor * 0.45), 3)

        if not eye_landmarks_available or tracking_confidence < 0.36:
            is_reliable = False
            unreliable_reason = "Eye tracking unavailable. Please check camera visibility and lighting."
        else:
            is_reliable = True
            unreliable_reason = None

        zone = classify_attention_zone(gaze_x, gaze_y, yaw, pitch) if is_reliable else "UNKNOWN"

        region_landmarks = {
            "left_eye": _extract_region_points(lms, LEFT_EYE_IDX),
            "right_eye": _extract_region_points(lms, RIGHT_EYE_IDX),
            "left_eyebrow": _extract_region_points(lms, LEFT_BROW_IDX),
            "right_eyebrow": _extract_region_points(lms, RIGHT_BROW_IDX),
            "nose": _extract_region_points(lms, NOSE_IDX),
            "mouth": _extract_region_points(lms, MOUTH_IDX),
            "face_outline": _extract_region_points(lms, FACE_OUTLINE_IDX),
            "head_position": {
                "center_x": round(float(lms[1].x), 4),
                "center_y": round(float(lms[1].y), 4),
                "yaw": round(yaw, 2),
                "pitch": round(pitch, 2),
                "roll": round(roll, 2),
            },
        }

        overlay_indices = [1, 33, 133, 159, 145, 362, 263, 386, 374, 468, 473, 61, 291, 152, 10]
        key_landmarks = [
            {"id": idx, "x": round(float(lms[idx].x), 4), "y": round(float(lms[idx].y), 4)}
            for idx in overlay_indices
            if idx < len(lms)
        ]

        return FrameObservation(
            timestamp_ms=timestamp_ms,
            camera_connected=True,
            model_available=True,
            face_detected=True,
            eye_landmarks_available=eye_landmarks_available,
            tracking_active=True,
            is_reliable=is_reliable,
            unreliable_reason=unreliable_reason,
            lighting_quality=lighting_quality,
            lighting_score=lighting_score,
            tracking_confidence=tracking_confidence,
            left_ear=round(left_ear, 4),
            right_ear=round(right_ear, 4),
            mean_ear=round(mean_ear, 4),
            left_eye_openness=left_openness,
            right_eye_openness=right_openness,
            is_eye_closed=is_eye_closed,
            left_eye_closed=left_closed,
            right_eye_closed=right_closed,
            gaze_x=round(gaze_x, 4),
            gaze_y=round(gaze_y, 4),
            head_yaw=round(yaw, 2),
            head_pitch=round(pitch, 2),
            head_roll=round(roll, 2),
            attention_zone=zone,
            facial_activity=facial_activity,
            face_bbox=bbox,
            key_landmarks=key_landmarks,
            region_landmarks=region_landmarks,
        )

    def _estimate_gaze(self, coords: np.ndarray) -> Tuple[float, float]:
        if coords.shape[0] < 478:
            return 0.0, 0.0
        l_iris = coords[468]
        r_iris = coords[473]

        l_outer, l_inner = coords[33], coords[133]
        r_inner, r_outer = coords[362], coords[263]

        l_width = max(1.0, float(np.linalg.norm(l_inner - l_outer)))
        r_width = max(1.0, float(np.linalg.norm(r_outer - r_inner)))

        l_x = ((l_iris[0] - l_outer[0]) / l_width - 0.5) * 2.0
        r_x = ((r_iris[0] - r_inner[0]) / r_width - 0.5) * 2.0
        gaze_x = float(np.clip((l_x + r_x) / 2.0, -1.0, 1.0))

        l_top, l_bot = coords[159], coords[145]
        r_top, r_bot = coords[386], coords[374]
        l_h = max(1.0, float(abs(l_bot[1] - l_top[1])))
        r_h = max(1.0, float(abs(r_bot[1] - r_top[1])))
        l_y = (0.5 - (l_iris[1] - l_top[1]) / l_h) * 2.0
        r_y = (0.5 - (r_iris[1] - r_top[1]) / r_h) * 2.0
        gaze_y = float(np.clip((l_y + r_y) / 2.0, -1.0, 1.0))
        return gaze_x, gaze_y

    def _estimate_head_pose(self, coords: np.ndarray, w: int, h: int) -> Tuple[float, float, float]:
        image_points = coords[POSE_LANDMARK_IDX].astype(np.float64)
        focal_length = float(w)
        center = (w / 2.0, h / 2.0)
        camera_matrix = np.array(
            [[focal_length, 0, center[0]], [0, focal_length, center[1]], [0, 0, 1]],
            dtype=np.float64,
        )
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)
        success, rotation_vec, _ = cv2.solvePnP(
            MODEL_3D_POINTS, image_points, camera_matrix, dist_coeffs, flags=cv2.SOLVEPNP_ITERATIVE
        )
        if not success:
            return 0.0, 0.0, 0.0
        rmat, _ = cv2.Rodrigues(rotation_vec)
        angles, _, _, _, _, _ = cv2.RQDecomp3x3(rmat)
        pitch = float(np.clip(angles[0], -60.0, 60.0))
        yaw = float(np.clip(angles[1], -75.0, 75.0))
        roll = float(np.clip(angles[2], -60.0, 60.0))
        return yaw, pitch, roll


_analyzer_instance: Optional[DriverVisionAnalyzer] = None


def get_vision_analyzer() -> DriverVisionAnalyzer:
    global _analyzer_instance
    if _analyzer_instance is None:
        _analyzer_instance = DriverVisionAnalyzer()
    return _analyzer_instance
