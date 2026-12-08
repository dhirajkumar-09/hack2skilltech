# Project MedSupply — AI Medicine Supply Intelligence Platform

**Predict · Plan · Prevent**

Project MedSupply is a full-stack healthcare supply-chain intelligence platform that predicts essential medicine stockouts before they happen, detects batch-level expiry risk via First-Expired, First-Out (FEFO) simulation, optimizes constraint-aware inter-facility redistribution, and generates lead-time-aware procurement plans with explainable AI support.

---

## Table of Contents

- [Key Capabilities](#key-capabilities)
- [Tech Stack](#tech-stack)
- [System Architecture](#system-architecture)
- [End-to-End Intelligence Workflow](#end-to-end-intelligence-workflow)
- [AI Copilot Request Pipeline](#ai-copilot-request-pipeline)
- [Security & Reliability Controls](#security--reliability-controls)
- [Project Structure](#project-structure)
- [Quick Start (Local)](#quick-start-local)
- [Environment Variables](#environment-variables)
- [Verification & Testing](#verification--testing)
- [API Reference](#api-reference)
- [Cloud Deployment (Render)](#cloud-deployment-render)

---

## Key Capabilities

- **Predictive Stockout Intelligence (`forecast_consumption`, `_simulate_fefo`)**: Combines Exponentially Weighted Moving Average (EWMA), 7-day vs. 21-day demand momentum, and OLS linear trend slope to project 14-day and 30-day inventory depletion and exact days-until-stockout (`DoS`).
- **FEFO Batch Expiry Intelligence (`compute_expiry_intelligence`)**: Simulates lot-by-lot FEFO dispensing across every facility to surface units likely to expire unconsumed (for example, Lot `BX-204` of **Medicine X** at **Facility B**).
- **Multi-Constraint Smart Redistribution (`compute_redistribution_proposals`)**: Matches donor surplus or expiring lots to at-risk facilities while enforcing transit time (`transit_hours < days_until_stockout`), 2–8°C cold-chain route compatibility, donor safety buffer preservation, courier trip capacity, and remaining arrival shelf life.
- **Intelligent Procurement Planning (`compute_procurement_recommendations`)**: Computes net-of-transfer Reorder Points (`ROP`) factoring supplier lead times, minimum order quantities (MOQ), and pack-size rounding.
- **Explainable AI Decision Intelligence & Copilot (`build_ai_recommendations`, `llm.py`)**: Explains *why* each risk occurs, *which* facilities are affected, and *how* each action changes coverage. Supports **Groq (`gsk_...`)**, **OpenRouter (`sk-or-...`)**, **OpenAI (`sk-...`)**, and **Google Gemini (`AIza...`)** with automatic deterministic fallback when offline or unconfigured.

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS v4, Lucide Icons |
| **Backend API** | Python 3.12+, FastAPI, Uvicorn, Pydantic v2, HTTPX |
| **Intelligence Engine** | Custom EWMA + OLS trend forecaster, FEFO simulator & constrained solver |
| **LLM Integration** | Multi-provider HTTPX router (`Groq`, `OpenRouter`, `OpenAI`, `Gemini`) + grounded local fallback |
| **Testing & Linting** | `pytest`, Node built-in test runner (`node --test`), TypeScript (`tsc -b`), `oxlint` |

---

## System Architecture

```mermaid
flowchart LR
    subgraph Client["Frontend SPA (React 19 + TypeScript + Vite + Tailwind CSS v4)"]
        UI_Dash["Dashboard & KPIs"]
        UI_Charts["Forecast Chart & Network Map"]
        UI_Views["Inventory / Predictions / Redistribution / Procurement / Reports / Settings"]
        UI_AI["Explainable Decision Modal & AI Supply Copilot"]
    end

    subgraph API["FastAPI Backend (backend/app/main.py)"]
        Sec["Security Middleware (Strict CSP, CORS, OWASP Headers, Rate Limiter, SafeIdPath)"]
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
        Seed["5-Facility / 24-Medicine Network (seed.py & seed_data.py)"]
        JSON["Thread-Safe Atomic JSON Store (backend/data/state.json)"]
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
    Routes -->|"Sanitized Telemetry Context"| Router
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
    E --> F{"Check Constraints: Transit < DoS, Cold-Chain 2-8C, Donor Buffer, Shelf-Life"}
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
    UI->>API: POST /api/copilot/ask (IP rate-limited)
    API->>Store: Compute live FEFO analyses, transfers, expiry & PO state
    Store->>LLM: Send sanitized telemetry + wrapped user_query
    alt Active API Key Connected (Groq / OpenRouter / OpenAI / Gemini)
        LLM-->>API: Live LLM grounded response
        API-->>UI: 200 OK (engine_source="gemini_live", model)
    else Key Missing, Offline, or Upstream Rejected
        Store-->>API: Deterministic grounded answer_copilot_question()
        API-->>UI: 200 OK (engine_source="local_fallback")
    end
    UI-->>User: Pure-React XSS-safe inline markdown + target view link
```

---

## Security & Reliability Controls

- **Content Security Policy & OWASP Headers**: Enforces `script-src 'self'`, `style-src 'self' https://fonts.googleapis.com` (no `'unsafe-inline'`), `object-src 'none'`, `frame-ancestors 'none'`, `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store` on `/api/*`, and `Strict-Transport-Security` over HTTPS / TLS proxy.
- **Abuse & Access Controls**: Per-IP sliding-window rate limiting on AI routes (`429` + `Retry-After`) and optional `READONLY_AI_CONFIG` / constant-time `MEDSUPPLY_ADMIN_TOKEN` guard on `POST /api/ai/configure`.
- **Input, Export & State Safety**: Strict `SafeIdPath` pattern matching (`^[A-Za-z0-9_-]{1,40}$`), Pydantic bounds validation, `<user_query>` prompt-injection isolation, formula-injection-safe CSV export (`sanitizeCsvCell`), and atomic `.tmp` + `.replace()` state persistence with corrupt-file recovery.

---

## Project Structure

```text
Challenge_hack_1/
├── Dockerfile                        # Multi-stage Node 22 + Python 3.12 production image
├── .dockerignore
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example                  # Template for LLM_API_KEY & LLM_MODEL (never commit .env)
│   ├── requirements.txt              # FastAPI, Uvicorn, Pydantic, Pytest, HTTPX
│   ├── app/
│   │   ├── main.py                   # FastAPI app, security headers, rate limiter, routes, SPA mount
│   │   ├── models.py                 # Bounded Pydantic schemas & regex validation
│   │   ├── seed_data.py              # Static catalog for 5 facilities, routes & 24 WHO medicines
│   │   ├── seed.py                   # Deterministic baseline scenario generator
│   │   ├── engine.py                 # Forecasting, FEFO simulator, redistribution, procurement & AI explainability
│   │   ├── store.py                  # Thread-safe atomic persistence, clock simulation & audit log
│   │   └── llm.py                    # Multi-provider LLM router + local fallback engine
│   └── tests/
│       ├── test_engine.py            # Core predictions, FEFO, cold-chain, scenarios & API workflow tests
│       └── test_security.py          # Security headers, CSP, CORS, rate limit, admin token & store recovery tests
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.ts                # Vite dev proxy (/api -> 127.0.0.1:8000) + Tailwind CSS v4
    ├── public/favicon.svg
    ├── tests/
    │   └── formatters.test.mjs       # Node unit tests for inline markdown & CSV sanitization
    └── src/
        ├── App.tsx                   # Application shell, top telemetry bar & view switcher
        ├── api/client.ts             # Typed fetch wrapper (supports VITE_API_BASE_URL)
        ├── types/supply.ts           # TypeScript domain contracts
        ├── utils/formatters.ts       # Pure inline-markdown tokenizer & CSV formula sanitizer
        ├── components/               # Sidebar, ForecastChart, NetworkMap, DecisionModal, CopilotDrawer
        └── pages/                    # Dashboard, Inventory, Predictions, Redistribution, Procurement, Reports, Settings
```

---

## Quick Start (Local)

### 1. Backend Setup

```bash
cd backend
python -m venv .venv
```

Activate / run with your platform's virtual environment:

- **Windows (PowerShell):**
  ```powershell
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  ```
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  pip install -r requirements.txt
  ```

### 2. Frontend Dependencies & Production Build

```bash
cd frontend
npm install
npm run build
```

### 3. Optional: Configure Live LLM Copilot

Copy `backend/.env.example` to `backend/.env` and set an API key (keep `backend/.env` out of git):

```env
LLM_API_KEY=gsk_your_groq_or_other_key_here
LLM_MODEL=qwen/qwen3.8-27b
```

Supported key prefixes: `gsk_` (Groq), `sk-or-` (OpenRouter), `sk-` (OpenAI), `AIza` (Google Gemini). Without a key, the platform runs on its deterministic grounded engine.

### 4. Run the Application

**Single-Server Production Mode** (FastAPI serves both `/api/*` and `frontend/dist`):

```bash
# Run from backend/
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

**Development Mode (Hot Reload)**:

- Terminal 1 (`backend/`): `uvicorn app.main:app --reload --port 8000`
- Terminal 2 (`frontend/`): `npm run dev` → Open `http://localhost:5173`

---

## Environment Variables

| Variable | Scope | Default | Description |
| --- | --- | --- | --- |
| `LLM_API_KEY` | Backend | *(empty)* | Live LLM key (`gsk_...`, `sk-or-...`, `sk-...`, or `AIza...`); falls back cleanly if unset |
| `LLM_MODEL` | Backend | `qwen/qwen3.8-27b` | Target model ID for the selected provider |
| `READONLY_AI_CONFIG` | Backend | `false` | Set `true` in shared deployments to disable runtime edits via `/api/ai/configure` |
| `MEDSUPPLY_ADMIN_TOKEN` | Backend | *(empty)* | Optional bearer header (`X-Admin-Token`) required when calling `/api/ai/configure` |
| `ALLOWED_ORIGINS` | Backend | Local dev origins | Comma-separated CORS allowlist (wildcards `*` are ignored) |
| `RENDER_EXTERNAL_URL` | Backend | *(empty)* | Automatically trusted by CORS when deployed on Render |
| `VITE_API_BASE_URL` | Frontend | `""` (same origin) | Optional backend origin when frontend and API are hosted on separate domains |

---

## Verification & Testing

Run backend tests (`backend/`):

```bash
pytest -v
```

*(On Windows without activating the venv: `.\.venv\Scripts\python.exe -m pytest -v`)*

Run frontend tests, TypeScript check, production bundle & linter (`frontend/`):

```bash
npm test
npm run build
npm run lint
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
| `POST` | `/api/redistribution/custom` | Validate or execute a custom route transfer |
| `POST` | `/api/procurement/order` | Place purchase order (`in_transit` with ETA) |
| `POST` | `/api/procurement/{po_id}/receive` | Receive purchase order into facility inventory |
| `POST` | `/api/inventory/batch` | Add or update a facility batch lot |
| `POST` | `/api/inventory/consume` | Log clinical dispensing (FEFO deduction) |
| `POST` | `/api/simulation/advance` | Advance simulation clock (`1`–`14` days) |
| `POST` | `/api/simulation/scenario` | Apply `baseline`, `flu_surge`, `supplier_disruption`, or `expiry_crisis` |
| `POST` | `/api/simulation/reset` | Reset simulation to Day 0 Challenge Baseline |
| `PUT` | `/api/settings` | Update EWMA, service-level Z, risk thresholds & cold-chain rules |
| `POST` | `/api/copilot/ask` | Ask AI Supply Copilot (live LLM or grounded fallback) |
| `GET` | `/api/ai/status` | Inspect active LLM provider & connection status (masked key) |
| `POST` | `/api/ai/configure` | Save & verify a new LLM key (guarded by `READONLY_AI_CONFIG` / `X-Admin-Token`) |
| `GET` | `/api/reports/export` | Export full JSON supply-chain intelligence report |

---

## Cloud Deployment (Render)

### Option A — Single Web Service via Docker (Recommended)

1. Create a **New Web Service** on Render connected to `dhirajkumar-09/hack2skilltech`.
2. Set **Language** to **`Docker`** and **Branch** to `main` (builds from the root [Dockerfile](./Dockerfile)).
3. Add environment variables in the Render dashboard:
   - `LLM_API_KEY` *(your Groq/OpenRouter/OpenAI/Gemini key)*
   - `LLM_MODEL` *(e.g. `qwen/qwen3.8-27b`)*
   - *(Recommended for public demos)* `READONLY_AI_CONFIG=true` or `MEDSUPPLY_ADMIN_TOKEN=<strong-random-secret>`

### Option B — Separate Backend (`Python 3`) + Frontend (`Static Site`)

1. **Backend Web Service**: Root Directory `backend`, Build `pip install -r requirements.txt`, Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Env `ALLOWED_ORIGINS=https://<your-frontend>.onrender.com`.
2. **Frontend Static Site**: Root Directory `frontend`, Build `npm install && npm run build`, Publish Directory `dist`, Env `VITE_API_BASE_URL=https://<your-backend>.onrender.com`.
