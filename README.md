# NYDRIX AI
**Intelligence That Understands the Driver.**

AI-Powered Driver Cognitive Load Detection and Adaptive Safety Intelligence Platform.

> **Important Experimental Disclaimer:** NYDRIX AI estimates cognitive workload and fatigue indicators from indirect observable behavioural signals (eye aspect ratio, blink cadence, gaze direction, head pose) and driving context. Outputs are experimental estimates and are **not** medical diagnoses, objective psychological measurements, or certified vehicle safety assessments. NYDRIX AI never controls vehicle hardware.

---

## Architecture

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS (`#080808` obsidian + `#FF6B00` neon orange), Framer Motion, Recharts, Lucide React, EN/TA i18n.
- **Backend (`backend/`)**: Python 3.11, FastAPI, REST + WebSocket (`/api/v1/monitoring/ws/monitor/{session_id}`), SQLAlchemy (SQLite dev / PostgreSQL prod), PyJWT + bcrypt, ReportLab + Matplotlib PDF reports.
- **Computer Vision (`backend/app/cv/`)**: OpenCV + MediaPipe `FaceLandmarker` (478 landmarks including iris centers, EAR, PERCLOS, PnP head pose, lighting & tracking quality gates).
- **AI / ML Engines (`backend/app/ai/`)**:
  - `baseline_engine.py`: Personal cognitive baseline calibration & deviation tracking.
  - `workload_engine.py`: Experimental multi-signal workload scorer (`StandardScaler` + interpretable logistic weighting).
  - `fatigue_engine.py`: Non-diagnostic ocular fatigue analysis separated from cognitive load.
  - `predictive_engine.py`: Short-term probabilistic overload trend estimator.
  - `alert_engine.py`: Cooldown-protected adaptive safety alert engine (`LOW`, `MODERATE`, `HIGH`, `PERSISTENT`).
  - `environmental_engine.py`: Contextual risk scoring (clearly labeled `SIMULATED` unless external API keys are configured).
  - `companion_engine.py`: **NYDRIX Intelligence** conversational assistant grounded strictly in database telemetry.

## Database Schema (17 Tables)

`users`, `driver_profiles`, `driver_baselines`, `monitoring_sessions`, `cognitive_metrics`, `attention_metrics`, `fatigue_metrics`, `environmental_conditions`, `alerts`, `cognitive_events`, `recommendations`, `scenarios`, `notifications`, `user_settings`, `privacy_preferences`, `fleet_profiles`, `audit_logs`.

---

## Setup & Startup Instructions

### 1. Environment Configuration
Copy `.env.example` to `.env` in the repository root and customize secrets (such as `JWT_SECRET_KEY` and optional `DATABASE_URL` for PostgreSQL).

### 2. Backend Setup (Python 3.11 + FastAPI)
```powershell
cd backend
# Create Python 3.11 virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Start FastAPI server (auto-creates database tables & seeds 9 scenarios + demo accounts)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend Setup (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 4. Demo Accounts
- **Driver Account:** `driver@nydrix.ai` / `Nydrix@2026`
- **Fleet Admin Account:** `fleet@nydrix.ai` / `FleetAdmin@2026`

---

## Running Tests

### Backend Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend Tests & Production Build
```powershell
cd frontend
npm test
npm run build
```
