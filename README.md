# Project MedSupply — AI Medicine Supply Intelligence Platform

**Predict • Plan • Prevent**

Project MedSupply is an AI-powered medicine supply-chain intelligence platform designed to prevent essential medicine stockouts before they occur, minimize expiry wastage, and intelligently coordinate inter-facility stock redistribution and procurement across healthcare networks.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Client["Frontend SPA (React 19 + TypeScript + Vite + Tailwind v4)"]
        UI_Dash["Dashboard & KPIs"]
        UI_Charts["Forecast Chart & Network Map"]
        UI_Views["Inventory / Predictions / Redistribution / Procurement / Reports / Settings"]
        UI_AI["Explainable Decision Modal & AI Supply Copilot"]
    end

    subgraph API["FastAPI Backend (backend/app/main.py)"]
        Sec["Security Middleware (CSP, CORS, X-Frame-Options, Path Traversal Guard)"]
        Routes["REST Endpoints (/api/*) & Static SPA Serving"]
    end

    subgraph Engine["Supply-Chain Intelligence Engine (backend/app/engine.py)"]
        Forecast["Demand Forecasting (EWMA + 7d/21d Momentum + OLS Slope)"]
        FEFO["FEFO Batch Depletion & Expiry Wastage Simulator"]
        Redist["Multi-Constraint Redistribution Solver"]
        Procure["Net-of-Transfer ROP & Procurement Planner"]
        Explain["Explainable AI Decision Cards & Grounded Q&A"]
    end

    subgraph State["State & Persistence (backend/app/store.py)"]
        Seed["Simulated 5-Facility / 24-Medicine Network (seed.py)"]
        JSON["Thread-Safe JSON Store (backend/data/state.json)"]
    end

    subgraph LLM["Multi-Provider LLM Router (backend/app/llm.py)"]
        Router["Key-Prefix Auto-Router (Groq / OpenRouter / OpenAI / Gemini)"]
        Fallback["Deterministic Grounded Fallback (Zero-Key Safe Mode)"]
    end

    Client -->|"JSON over HTTP"| Sec --> Routes
    Routes --> State
    State <--> Seed
    State <--> JSON
    State --> Engine
    Routes -->|"Grounded Telemetry Context"| Router
    Router -.->|"200 Live LLM"| UI_AI
    Router -.->|"401/403/Offline Fallback"| Fallback --> UI_AI
```

---

## End-to-End Intelligence Workflow

```mermaid
flowchart TD
    A["1. Ingest Telemetry: Batch Lots, Expiry Dates, 30-Day Consumption & Route Constraints"] --> B["2. Demand Forecast: EWMA + Trend Momentum + Safety Stock"]
    B --> C["3. FEFO Simulation: Day-by-Day Depletion (Day 0 to Day 30)"]
    C --> D{"Stockout <= 7d OR Unconsumed Batch Expiry?"}
    D -->|"Yes — Critical / Expiring"| E["4. Smart Redistribution Solver"]
    E --> F{"Check Route Constraints: Transit < DoS, Cold-Chain 2-8C, Donor Buffer, Shelf-Life"}
    F -->|"All Passed"| G["5a. Propose Inter-Facility Transfer (Prioritizing Expiring Lots)"]
    F -->|"Blocked or Network Deficit Remains"| H["5b. Intelligent Procurement Plan (Lead Time + Pack Rounding)"]
    G --> I["6. Explainable AI Cards & Decision Modal (Why / Affected / Impact)"]
    H --> I
    I --> J["7. Authorized Officer Action (Approve Transfer / Place PO / Advance Clock)"]
    J --> K["8. Live Inventory Mutation, Audit Log Entry & Forecast Recalculation"]
    K --> B
```

---

## AI Copilot Request Pipeline

```mermaid
sequenceDiagram
    actor User as Pharmacist / Coordinator
    participant UI as CopilotDrawer (React)
    participant API as FastAPI (/api/copilot/ask)
    participant Store as SupplyStore + Engine
    participant LLM as Multi-Provider LLM (llm.py)

    User->>UI: Ask question (e.g. "Why is Facility A at risk for Medicine X?")
    UI->>API: POST /api/copilot/ask
    API->>Store: Compute live FEFO analyses, transfers, expiry & PO state
    Store->>LLM: Send structured live telemetry + question
    alt Active API Key Connected (Groq / OpenRouter / OpenAI / Gemini)
        LLM-->>API: Live LLM grounded response
        API-->>UI: 200 OK (engine_source="gemini_live", model)
    else Key Missing, Offline, or Upstream Rejected
        Store-->>API: Deterministic grounded answer_copilot_question()
        API-->>UI: 200 OK (engine_source="local_fallback")
    end
    UI-->>User: Safe XSS-escaped markdown rendering + action route link
```

---

## Core Intelligence Features

1. **Predictive Stockout Intelligence (`forecast_consumption`, `_simulate_fefo`)**:
   - Uses Exponentially Weighted Moving Average (`ewma_alpha`), 7-day vs. 21-day momentum, and OLS linear slope to project 14-day and 30-day depletion with uncertainty bands and exact `days_until_stockout`.
2. **Medicine Expiry Intelligence (`compute_expiry_intelligence`)**:
   - Simulates lot-by-lot **FEFO (First-Expired, First-Out)** consumption at each facility to detect units that will expire unconsumed (for example, `BX-204` of **Medicine X** at **Facility B**).
3. **Smart Resource Redistribution (`compute_redistribution_proposals`)**:
   - Matches donor surplus/expiring lots with at-risk facilities while verifying transit window (`transit_hours < days_until_stockout`), 2–8°C cold-chain route compatibility, donor safety buffer preservation, courier capacity, and arrival shelf-life.
4. **Intelligent Procurement Planning (`compute_procurement_recommendations`)**:
   - Calculates regional Reorder Points (`ROP`), factors in coordinated inter-facility transfers, and generates lead-time-aware purchase orders rounded to supplier pack sizes and MOQs.
5. **Explainable AI Decision Intelligence & Multi-Provider Copilot (`build_ai_recommendations`, `llm.py`)**:
   - Explains **why** a shortage occurs, **which** facilities are impacted, and **how** each intervention changes days of coverage.
   - Supports **Groq (`gsk_...`)**, **OpenRouter (`sk-or-...`)**, **OpenAI (`sk-...`)**, and **Google Gemini (`AIza...`)** with automatic deterministic local fallback when offline or unconfigured.

---

## Project Structure

```text
Challenge_hack_1/
├── Dockerfile                      # Multi-stage Node 22 + Python 3.12 production build
├── .dockerignore
├── README.md
├── backend/
│   ├── .env.example                # Safe template for LLM_API_KEY & LLM_MODEL
│   ├── requirements.txt            # FastAPI, Uvicorn, Pydantic, Pytest, HTTPX
│   ├── app/
│   │   ├── main.py                 # FastAPI app, CORS, CSP/security headers, SPA serving
│   │   ├── models.py               # Pydantic schemas & bounded input validation
│   │   ├── seed.py                 # 5-facility / 24-medicine simulated dataset
│   │   ├── engine.py               # Forecasting, FEFO expiry, redistribution & procurement
│   │   ├── store.py                # Thread-safe state mutations, simulation clock & audit log
│   │   └── llm.py                  # Multi-provider LLM client + local fallback cache
│   └── tests/
│       ├── test_engine.py          # Core math, FEFO, cold-chain, scenarios & API workflow tests
│       └── test_security.py        # Security headers, CORS, traversal, XSS & LLM key tests
└── frontend/
    ├── package.json
    ├── vite.config.ts              # Vite dev proxy (/api -> 127.0.0.1:8000) + Tailwind v4
    └── src/
        ├── App.tsx                 # Main shell, top intelligence bar & view router
        ├── api/client.ts           # Typed API client supporting VITE_API_BASE_URL
        ├── types/supply.ts         # TypeScript domain interfaces
        ├── components/             # Sidebar, ForecastChart, NetworkMap, DecisionModal, CopilotDrawer
        └── pages/                  # Dashboard, Inventory, Predictions, Redistribution, Procurement, Reports, Settings
```

---

## API Reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Service health check |
| `GET` | `/api/dashboard` | Full network KPIs, matrix, forecasts, proposals, POs & audit log |
| `GET` | `/api/predictions/{facility_id}/{medicine_id}` | 30-day history & 14-day FEFO trajectory detail |
| `POST` | `/api/transfers/{transfer_id}/approve` | Authorize & dispatch a proposed transfer |
| `POST` | `/api/transfers/{transfer_id}/complete` | Confirm delivery & stock-in at recipient facility |
| `POST` | `/api/transfers/{transfer_id}/reject` | Decline a transfer proposal with audit note |
| `POST` | `/api/redistribution/custom` | Validate or execute custom route transfer |
| `POST` | `/api/procurement/order` | Place purchase order (`in_transit` with ETA) |
| `POST` | `/api/procurement/{po_id}/receive` | Receive purchase order into facility inventory |
| `POST` | `/api/inventory/batch` | Add or update facility batch lot |
| `POST` | `/api/inventory/consume` | Log clinical dispensing (FEFO deduction) |
| `POST` | `/api/simulation/advance` | Advance simulation clock (`1`–`14` days) |
| `POST` | `/api/simulation/scenario` | Apply `baseline`, `flu_surge`, `supplier_disruption`, or `expiry_crisis` |
| `POST` | `/api/simulation/reset` | Reset simulation to Day 0 Challenge Baseline |
| `PUT` | `/api/settings` | Update EWMA, service-level Z, thresholds & cold-chain rules |
| `POST` | `/api/copilot/ask` | Ask AI Supply Copilot (live LLM or grounded fallback) |
| `GET` | `/api/ai/status` | Inspect active LLM provider & connection status (masked key) |
| `POST` | `/api/ai/configure` | Save & verify a new LLM key in local gitignored `.env` |
| `GET` | `/api/reports/export` | Export full JSON supply-chain intelligence report |

---

## Quick Start (Local)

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

### 2. Optional: Enable Live LLM Copilot (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and set an active key (never commit `.env`):
```env
LLM_API_KEY=gsk_your_groq_or_other_key_here
LLM_MODEL=qwen/qwen3.8-27b
```
Supported key prefixes: `gsk_` (Groq), `sk-or-` (OpenRouter), `sk-` (OpenAI), `AIza` (Google Gemini). Without a key, the platform runs cleanly on its deterministic grounded engine.

### 3. Run Single-Server Production Mode
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000`.

### 4. Development Mode (Hot Reload)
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

### 5. Run Verification Checks
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v

cd ..\frontend
npx tsc --noEmit
npm run lint
```

---

## Cloud Deployment (Render)

### Option A — Single Web Service via Docker (Recommended)
1. Create a **New Web Service** on Render connected to `dhirajkumar-09/hack2skilltech`.
2. Set **Language** to **`Docker`** and **Branch** to `main` (uses root [Dockerfile](file:///c:/Challenge_hack_1/Dockerfile)).
3. *(Optional)* Add `LLM_API_KEY` and `LLM_MODEL` under **Environment Variables**.

### Option B — Separate Backend (`Python 3`) + Frontend (`Static Site`)
1. **Backend Web Service**: Root Directory `backend`, Build `pip install -r requirements.txt`, Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Env `ALLOWED_ORIGINS=https://<your-frontend>.onrender.com`.
2. **Frontend Static Site**: Root Directory `frontend`, Build `npm install && npm run build`, Publish Directory `dist`, Env `VITE_API_BASE_URL=https://<your-backend>.onrender.com`.
