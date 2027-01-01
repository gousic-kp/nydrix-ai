# NYDRIX AI — `model_data/`

Central repository folder containing all machine learning models, training datasets, and evaluation metadata for **NYDRIX AI**:

| File | Description |
|---|---|
| `face_landmarker.task` | Google MediaPipe 478-point Face Landmarker model (including iris landmarks 468–477) used for real-time 8-region face & individual left/right eye tracking. |
| `driver_cognitive_dataset.csv` | 360-row labeled synthetic benchmark dataset (`LOW`, `MODERATE`, `HIGH` cognitive workload & eye-closure metrics across 11 behavioral and contextual features). |
| `cognitive_workload_rf.joblib` | Trained scikit-learn `Pipeline` (`StandardScaler` + `RandomForestClassifier`, 120 trees) trained on `driver_cognitive_dataset.csv`. |
| `model_metadata.json` | JSON report containing feature columns, classes, holdout accuracy, macro F1 score, confusion matrix, feature importances, and timestamp. |

> **Note:** `backend/models/face_landmarker.task` and `backend/data/driver_cognitive_dataset.csv` are kept alongside `backend/` so standalone container builds (e.g., `backend/Dockerfile.vercel`) remain self-contained, while local execution reads and syncs directly with `model_data/`.
