"""Synthetic Benchmark Driver Cognitive Load & Eye-Closure Dataset + Scikit-Learn Training Engine."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DATASET_PATH = DATA_DIR / "driver_cognitive_dataset.csv"
PROJECT_ROOT = Path(__file__).resolve().parents[3]
MODEL_DATA_DIR = PROJECT_ROOT / "model_data"

FEATURE_COLUMNS = [
    "blink_frequency_bpm",
    "mean_ear",
    "eye_closure_ratio",
    "eye_closure_duration_ms",
    "gaze_change_rate",
    "gaze_variance",
    "head_movement_rate",
    "facial_movement_index",
    "attention_consistency",
    "environmental_complexity",
    "session_duration_min",
]

CLASSES = ["LOW", "MODERATE", "HIGH"]

DATASET_DISCLAIMER = (
    "Synthetic benchmark research dataset generated from realistic behavioural ranges "
    "for prototype ML training and evaluation. Not derived from clinical patient records."
)


def generate_benchmark_dataset(path: Path = DATASET_PATH, rows_per_class: int = 120) -> pd.DataFrame:
    """Create a deterministic 360-row labeled driver cognitive workload & eye-closure dataset."""
    rng = np.random.default_rng(42)
    records: List[Dict[str, Any]] = []

    specs = {
        "LOW": {
            "blink": (15.5, 2.2),
            "ear": (0.30, 0.022),
            "perclos": (0.04, 0.02),
            "closure_ms": (120.0, 35.0),
            "gaze_rate": (0.14, 0.06),
            "gaze_var": (0.045, 0.015),
            "head_mv": (0.09, 0.03),
            "facial": (0.05, 0.02),
            "attention": (89.0, 5.0),
            "env": (22.0, 8.0),
            "dur": (18.0, 10.0),
            "score": (26.0, 8.0),
            "scenarios": ["Clear Highway", "Suburban Morning"],
            "fatigue": "NORMAL",
        },
        "MODERATE": {
            "blink": (13.0, 3.0),
            "ear": (0.27, 0.026),
            "perclos": (0.10, 0.04),
            "closure_ms": (220.0, 65.0),
            "gaze_rate": (0.36, 0.09),
            "gaze_var": (0.095, 0.025),
            "head_mv": (0.22, 0.06),
            "facial": (0.11, 0.03),
            "attention": (72.0, 7.0),
            "env": (54.0, 11.0),
            "dur": (42.0, 18.0),
            "score": (57.0, 7.0),
            "scenarios": ["Urban Peak Traffic", "Rainy Arterial", "Night Expressway"],
            "fatigue": "MILD",
        },
        "HIGH": {
            "blink": (10.2, 3.8),
            "ear": (0.22, 0.035),
            "perclos": (0.22, 0.07),
            "closure_ms": (520.0, 220.0),
            "gaze_rate": (0.64, 0.14),
            "gaze_var": (0.17, 0.045),
            "head_mv": (0.41, 0.11),
            "facial": (0.20, 0.05),
            "attention": (50.0, 10.0),
            "env": (80.0, 10.0),
            "dur": (85.0, 32.0),
            "score": (82.0, 7.5),
            "scenarios": ["Dense Fog Interchange", "Distracted Urban", "Prolonged Fatigue"],
            "fatigue": "ELEVATED",
        },
    }

    sample_id = 1
    for label in CLASSES:
        sp = specs[label]
        for i in range(rows_per_class):
            records.append(
                {
                    "sample_id": f"NYX-{sample_id:04d}",
                    "scenario": sp["scenarios"][i % len(sp["scenarios"])],
                    "blink_frequency_bpm": round(float(np.clip(rng.normal(*sp["blink"]), 4.0, 34.0)), 2),
                    "mean_ear": round(float(np.clip(rng.normal(*sp["ear"]), 0.12, 0.42)), 4),
                    "eye_closure_ratio": round(float(np.clip(rng.normal(*sp["perclos"]), 0.0, 0.65)), 4),
                    "eye_closure_duration_ms": round(float(np.clip(rng.normal(*sp["closure_ms"]), 40.0, 3500.0)), 1),
                    "gaze_change_rate": round(float(np.clip(rng.normal(*sp["gaze_rate"]), 0.0, 1.5)), 3),
                    "gaze_variance": round(float(np.clip(rng.normal(*sp["gaze_var"]), 0.005, 0.5)), 4),
                    "head_movement_rate": round(float(np.clip(rng.normal(*sp["head_mv"]), 0.01, 1.2)), 4),
                    "facial_movement_index": round(float(np.clip(rng.normal(*sp["facial"]), 0.01, 0.6)), 4),
                    "attention_consistency": round(float(np.clip(rng.normal(*sp["attention"]), 15.0, 99.5)), 1),
                    "environmental_complexity": round(float(np.clip(rng.normal(*sp["env"]), 5.0, 98.0)), 1),
                    "session_duration_min": round(float(np.clip(rng.normal(*sp["dur"]), 1.0, 240.0)), 1),
                    "workload_score": round(float(np.clip(rng.normal(*sp["score"]), 8.0, 97.0)), 1),
                    "workload_label": label,
                    "fatigue_label": sp["fatigue"],
                    "data_origin": "SYNTHETIC_BENCHMARK",
                }
            )
            sample_id += 1

    df = pd.DataFrame(records)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return df


class DatasetModelEngine:
    """Manages loading, expanding, training, and evaluating the workload classifier on CSV data."""

    def __init__(self, path: Path = DATASET_PATH) -> None:
        self.path = path
        self.pipeline: Optional[Pipeline] = None
        self.evaluation: Dict[str, Any] = {}
        self.last_trained_at: Optional[str] = None
        self.ensure_and_train()

    def load_dataframe(self) -> pd.DataFrame:
        if not self.path.exists():
            return generate_benchmark_dataset(self.path)
        return pd.read_csv(self.path)

    def ensure_and_train(self) -> Dict[str, Any]:
        df = self.load_dataframe()
        return self.train_from_dataframe(df)

    def train_from_dataframe(self, df: pd.DataFrame) -> Dict[str, Any]:
        valid = df.dropna(subset=FEATURE_COLUMNS + ["workload_label"]).copy()
        valid = valid[valid["workload_label"].isin(CLASSES)]
        if len(valid) < 15:
            raise ValueError("Dataset must contain at least 15 valid labeled rows.")

        X = valid[FEATURE_COLUMNS].astype(float).values
        y = valid["workload_label"].astype(str).values

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )

        pipe = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", RandomForestClassifier(n_estimators=120, max_depth=8, random_state=42)),
            ]
        )
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)

        acc = round(float(accuracy_score(y_test, preds)), 4)
        f1 = round(float(f1_score(y_test, preds, average="macro")), 4)
        cm = confusion_matrix(y_test, preds, labels=CLASSES).tolist()

        importances_raw = pipe.named_steps["clf"].feature_importances_
        feature_importances = sorted(
            [
                {"feature": col, "importance": round(float(imp), 4)}
                for col, imp in zip(FEATURE_COLUMNS, importances_raw)
            ],
            key=lambda x: x["importance"],
            reverse=True,
        )

        self.pipeline = pipe
        self.last_trained_at = datetime.now(timezone.utc).isoformat()
        self.evaluation = {
            "model_name": "RandomForestClassifier (StandardScaler Pipeline)",
            "total_samples": int(len(valid)),
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "accuracy": acc,
            "macro_f1": f1,
            "labels": CLASSES,
            "confusion_matrix": cm,
            "feature_importances": feature_importances,
            "last_trained_at": self.last_trained_at,
        }
        self._persist_model_artifacts()
        return self.evaluation

    def _persist_model_artifacts(self) -> None:
        if self.pipeline is None:
            return
        targets = [self.path.parent]
        if self.path == DATASET_PATH and MODEL_DATA_DIR.exists():
            targets.append(MODEL_DATA_DIR)
        for directory in targets:
            try:
                directory.mkdir(parents=True, exist_ok=True)
                joblib.dump(self.pipeline, directory / "cognitive_workload_rf.joblib")
                meta = {
                    **self.evaluation,
                    "feature_columns": FEATURE_COLUMNS,
                    "classes": CLASSES,
                    "disclaimer": DATASET_DISCLAIMER,
                }
                (directory / "model_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
            except OSError:
                pass

    def predict_probabilities(self, feature_row: Dict[str, float]) -> Optional[Dict[str, Any]]:
        if self.pipeline is None:
            return None
        vec = np.array([[float(feature_row.get(c, 0.0)) for c in FEATURE_COLUMNS]], dtype=np.float64)
        probs = self.pipeline.predict_proba(vec)[0]
        clf_classes = list(self.pipeline.named_steps["clf"].classes_)
        prob_map = {str(cls): round(float(p), 3) for cls, p in zip(clf_classes, probs)}
        pred_label = max(prob_map, key=prob_map.get)
        return {"predicted_class": pred_label, "probabilities": prob_map}

    def overview(self, preview_limit: int = 25) -> Dict[str, Any]:
        df = self.load_dataframe()
        class_counts = df["workload_label"].value_counts().to_dict()
        origin_counts = (
            df["data_origin"].value_counts().to_dict()
            if "data_origin" in df.columns
            else {"SYNTHETIC_BENCHMARK": len(df)}
        )
        return {
            "dataset_path": "backend/data/driver_cognitive_dataset.csv",
            "total_rows": int(len(df)),
            "feature_columns": FEATURE_COLUMNS,
            "class_distribution": {c: int(class_counts.get(c, 0)) for c in CLASSES},
            "origin_breakdown": {str(k): int(v) for k, v in origin_counts.items()},
            "evaluation": self.evaluation,
            "preview_rows": df.head(preview_limit).to_dict(orient="records"),
            "disclaimer": DATASET_DISCLAIMER,
        }

    def append_rows(self, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        df = self.load_dataframe()
        cleaned = []
        next_num = len(df) + 1
        for r in rows:
            lbl = str(r.get("workload_label", "")).upper()
            if lbl not in CLASSES:
                continue
            item = {
                "sample_id": r.get("sample_id") or f"USR-{next_num:04d}",
                "scenario": str(r.get("scenario") or "User Added Sample"),
                "workload_label": lbl,
                "fatigue_label": str(r.get("fatigue_label") or "NORMAL").upper(),
                "workload_score": float(r.get("workload_score", 50.0)),
                "data_origin": str(r.get("data_origin") or "USER_UPLOADED"),
            }
            for col in FEATURE_COLUMNS:
                item[col] = float(r.get(col, 0.0))
            cleaned.append(item)
            next_num += 1

        if not cleaned:
            raise ValueError("No valid rows with workload_label in {LOW, MODERATE, HIGH}.")

        merged = pd.concat([df, pd.DataFrame(cleaned)], ignore_index=True)
        merged.to_csv(self.path, index=False)
        if self.path == DATASET_PATH and MODEL_DATA_DIR.exists():
            try:
                merged.to_csv(MODEL_DATA_DIR / "driver_cognitive_dataset.csv", index=False)
            except OSError:
                pass
        eval_res = self.train_from_dataframe(merged)
        return {"added_rows": len(cleaned), "total_rows": int(len(merged)), "evaluation": eval_res}


_dataset_engine: Optional[DatasetModelEngine] = None


def get_dataset_engine() -> DatasetModelEngine:
    global _dataset_engine
    if _dataset_engine is None:
        _dataset_engine = DatasetModelEngine()
    return _dataset_engine
