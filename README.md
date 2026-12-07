# Project MedSupply — AI Medicine Supply Intelligence Platform

**Predict • Plan • Prevent**

Project MedSupply is an AI-powered medicine supply-chain intelligence platform that predicts medicine stockouts, identifies batch-level expiry wastage risks, recommends constraint-aware inter-facility stock redistribution, plans lead-time-aware procurement, and explains every supply-chain decision clearly for authorized personnel.

## Architecture

- **Backend (`backend/`)**: Python 3.14 + FastAPI + Pydantic
  - `app/engine.py`: EWMA + 7d/21d momentum + OLS demand forecasting, FEFO batch depletion & wastage simulation, multi-constraint redistribution optimizer (cold-chain, transit window, arrival shelf-life, donor buffer), regional net-of-transfer Reorder Point procurement planner, and grounded AI Supply Copilot.
  - `app/seed.py`: Simulated 5-facility healthcare network (`Facility A` – `Facility E`) tracking 24 essential medicines including the Challenge Example (`Medicine X`, `Medicine Y`, `Medicine Z`).
  - `app/store.py` & `app/main.py`: Thread-safe JSON-persisted simulation store and REST API (`/api/*`) + static frontend serving.
- **Frontend (`frontend/`)**: React 19 + TypeScript + Vite + Tailwind CSS v4 + Lucide Icons
  - Interactive **Dashboard** with KPI cards, **Predictive Stockout Forecast** chart, **Facility Inventory Overview** network map, **AI Recommendations** cards, and **Spotlight Matrix**.
  - Dedicated views for **Inventory**, **Predictions & Expiry**, **Redistribution**, **Procurement**, **Reports & Audit**, **Settings & Scenarios**, plus **Explainable AI Decision Modal** and **AI Supply Copilot** drawer.

## Quick Start

### 1. Install Dependencies & Build Frontend
Backend:
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Frontend:
```powershell
cd frontend
npm install
npm run build
```

### 2. Run Backend & Built Platform (Single Command)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in your browser.

### 3. Development Mode (Hot Reload)
Backend:
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
Frontend:
```powershell
cd frontend
npm run dev
```
Open `http://localhost:5173`.

### 4. Run Automated Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
