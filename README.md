# CivicPredict — Predictive Public Infrastructure Maintenance

> Shift civic governance from **reactive complaint counting** to **proactive asset lifecycle intelligence**.

CivicPredict analyzes past citizen complaints, maintenance logs, GPS spatial clusters, asset age, and seasonal risk to calculate a **0–100 risk score** per public asset (streetlights, roads/potholes, stormwater drains) and tell municipal officers **what will likely fail next — and whether to repair or replace it.**

---

## Architecture

Following the project specification (`CivicPredict_Project_Explained.pdf`), the **ML Prediction Service** is deliberately separated from the main FastAPI CRUD layer:

```
civic-predict/
├── frontend/          # React 18 (Vite) + Tailwind CSS + Leaflet + Recharts (PWA-ready)
├── backend/           # FastAPI REST API + SQLAlchemy + JWT OTP Auth + Spatial 28m Check
├── ml_service/        # Separate Python Analytics & ML Service
│   ├── features.py        # 7-factor feature builder + lifecycle cost ratios
│   ├── rule_scorer.py     # Stage 1: Transparent rule-based weighted score (0–100)
│   ├── ml_model.py        # Stage 2: Random Forest 30-day failure prob + DBSCAN hotspots
│   ├── photo_analyzer.py  # Photo/text category check & severity estimator (CNN-ready hook)
│   ├── run_scoring.py     # Orchestrates scoring runs & triggers officer risk alerts
│   └── scheduler.py       # Nightly cron/APScheduler runner
├── db/
│   └── postgres_postgis_schema.sql  # Production PostgreSQL + PostGIS migration
├── sample_import_complaints.csv     # Test CSV for the Super Admin bulk import tool
└── docker-compose.yml               # Optional containerized PostGIS stack
```

---

## Quick Start (Local)

### 1. Backend API (port 8000)

```powershell
cd civic-predict
python -m venv .venv
.\.venv\Scripts\activate
pip install -r backend\requirements.txt
cd backend
uvicorn app.main:app --reload --port 8000
```

On first boot, the backend automatically creates tables, seeds **3 wards**, **105 tracked assets** (including hero **Streetlight `#SL-2231` in Ward 14**), **~1,000 synthetic complaints**, **maintenance records**, and runs the initial **hybrid ML scoring pipeline**.

Interactive API docs: http://localhost:8000/docs

### 2. Frontend Web App (port 5173)

In a second terminal:

```powershell
cd civic-predict\frontend
npm install
npm run dev
```

Open http://localhost:5173

### 3. Run the Separate ML Scoring Service (Optional CLI / Nightly Job)

```powershell
cd civic-predict
.\.venv\Scripts\python.exe -m ml_service.scheduler --once
```

---

## Demo Roles (One-Click or OTP Login)

In prototype mode, OTP login accepts **`123456`** (production plugs into MSG91 / Twilio / Firebase Auth).

| Role | Capabilities |
|---|---|
| **Citizen** | Report issue with photo + GPS map pin, live 28m duplicate detection & upvote, track status timeline, view nearby issues |
| **Field Engineer / Staff** | View assigned tasks, update status, upload before/after photos, log repair cause & cost (`₹`) |
| **Municipal Officer / Admin** | Executive dashboard, **Civic Risk Map** (heatmap + DBSCAN hotspots + explainability drawer), Priority List, Complaint Management, Analytics & CSV/PDF export |
| **Super Admin** | Manage wards, departments, users, bulk **CSV/Excel historical data import**, trigger ML scoring modes & monsoon simulations |

---

## Two-Stage Prediction Engine

### Stage 1: Rule-Based Weighted Score (0–100)
```
Risk = w1 * complaints in last 90 days
     + w2 * repeat-failure count
     + w3 * (1 / days since last repair)
     + w4 * asset age vs expected lifespan
     + w5 * average report severity
     + w6 * complaint density of nearby assets (150m)
     + w7 * seasonal factor (monsoon risk for drains/roads)
```

### Stage 2: Machine Learning (scikit-learn)
- **RandomForestClassifier**: predicts probability of failure in the next 30 days with cross-validated ROC-AUC and feature importances.
- **DBSCAN (Haversine metric)**: clusters elevated-risk assets into geographic failure hotspots on the Risk Map.
- **Hybrid Blend**: `0.60 × Rule Score + 0.40 × ML Score` (switchable to rule-only or ML-only in Admin).

---

## Key Pitch Highlights

- **Data Dependency**: Onboard municipalities ward-by-ward using the built-in CSV/Excel import tool (`sample_import_complaints.csv`). Prototype uses synthetic Ward 14 / 12 / 15 data — clearly state that real-world accuracy depends on municipal historical logs.
- **Privacy**: Raw citizen phone numbers are **never** exposed in public endpoints or CSV exports; staff/admin views display masked numbers only.
- **Explainability**: Every asset score displays its exact weighted factor contributions so officials never have to trust a black box.
- **Differentiator**: Moves from "how many complaints?" to **"replace `#SL-2231` instead of repairing it a 5th time"** — quantifying estimated annual cost savings.

---

## Switching to PostgreSQL + PostGIS (Production)

1. Execute `db/postgres_postgis_schema.sql` on Supabase or PostgreSQL with PostGIS.
2. Set `DATABASE_URL=postgresql://...` in environment.
3. Replace the Haversine helper in `backend/app/geo.py` with the `ST_DWithin` query documented in the schema file.
