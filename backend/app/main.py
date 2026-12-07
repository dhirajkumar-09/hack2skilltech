"""FastAPI HTTP server exposing Project MedSupply intelligence APIs."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.models import (
    AdjustBatchRequest,
    AdvanceSimulationRequest,
    ApplyScenarioRequest,
    CopilotQueryRequest,
    CustomTransferRequest,
    EngineSettings,
    LogConsumptionRequest,
    PlaceOrderRequest,
    TransferDecisionRequest,
)
from app.store import SupplyStore


app = FastAPI(
    title="Project MedSupply — AI Medicine Supply Intelligence Platform",
    version="1.0.0",
    description="Predictive stockout, expiry intelligence, smart redistribution, and procurement planning API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

store = SupplyStore()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "project-medsupply"}


@app.get("/api/dashboard")
def get_dashboard() -> dict:
    return store.get_dashboard_payload()


@app.get("/api/predictions/{facility_id}/{medicine_id}")
def get_prediction_detail(facility_id: str, medicine_id: str) -> dict:
    try:
        return store.get_predictions_detail(facility_id, medicine_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/transfers/{transfer_id}/approve")
def approve_transfer(transfer_id: str, req: TransferDecisionRequest) -> dict:
    try:
        return store.approve_transfer(transfer_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/transfers/{transfer_id}/complete")
def complete_transfer(transfer_id: str) -> dict:
    try:
        return store.complete_transfer(transfer_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/transfers/{transfer_id}/reject")
def reject_transfer(transfer_id: str, req: TransferDecisionRequest) -> dict:
    try:
        return store.reject_transfer(transfer_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/redistribution/custom")
def custom_transfer(req: CustomTransferRequest) -> dict:
    try:
        return store.check_or_create_custom_transfer(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/procurement/order")
def place_order(req: PlaceOrderRequest) -> dict:
    try:
        return store.place_order(req)
    except StopIteration as exc:
        raise HTTPException(status_code=404, detail="Facility or medicine not found") from exc


@app.post("/api/procurement/{po_id}/receive")
def receive_order(po_id: str) -> dict:
    try:
        return store.receive_order(po_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/inventory/batch")
def adjust_batch(req: AdjustBatchRequest) -> dict:
    try:
        return store.adjust_batch(req)
    except StopIteration as exc:
        raise HTTPException(status_code=404, detail="Facility or medicine not found") from exc


@app.post("/api/inventory/consume")
def log_consumption(req: LogConsumptionRequest) -> dict:
    try:
        return store.log_consumption(req)
    except StopIteration as exc:
        raise HTTPException(status_code=404, detail="Facility or medicine not found") from exc


@app.post("/api/simulation/advance")
def advance_simulation(req: AdvanceSimulationRequest) -> dict:
    return store.advance_days(req.days)


@app.post("/api/simulation/scenario")
def apply_scenario(req: ApplyScenarioRequest) -> dict:
    return store.apply_scenario(req.scenario)


@app.post("/api/simulation/reset")
def reset_simulation() -> dict:
    return store.reset_baseline()


@app.put("/api/settings")
def update_settings(settings: EngineSettings) -> dict:
    return store.update_settings(settings)


@app.post("/api/copilot/ask")
def ask_copilot(req: CopilotQueryRequest) -> dict:
    return store.ask_copilot(req.question)


@app.get("/api/reports/export")
def export_report() -> JSONResponse:
    payload = store.get_dashboard_payload()
    return JSONResponse(
        content={
            "platform": "Project MedSupply",
            "day": payload["current_day"],
            "scenario": payload["scenario_name"],
            "kpis": payload["kpis"],
            "ai_recommendations": payload["ai_recommendations"],
            "transfers": payload["transfers"],
            "purchase_orders": payload["purchase_orders"],
            "expiry_alerts": payload["expiry_alerts"],
            "audit_log": payload["audit_log"],
        }
    )


# Serve built frontend assets when available
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str) -> FileResponse:
        target = FRONTEND_DIST / full_path
        if target.is_file():
            return FileResponse(str(target))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
