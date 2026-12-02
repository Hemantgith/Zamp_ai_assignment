from __future__ import annotations

import os

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.fixtures import SCENARIO_DATA, get_ledger, scenario_summaries
from app.models import LedgerResponse, ProcessResponse, ScenarioSummary
from app.service import process_invoice, process_scenario

app = FastAPI(
    title="Invoice Processing — from PDF to Decision",
    version="1.0.0",
    description="Auditable invoice extraction, purchase-order reconciliation, and policy decisions.",
)
frontend_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_PDF_BYTES = 15 * 1024 * 1024


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/scenarios", response_model=list[ScenarioSummary])
def scenarios() -> list[ScenarioSummary]:
    return scenario_summaries()


@app.post("/invoices/process", response_model=ProcessResponse)
async def process_uploaded_invoice(
    file: UploadFile = File(...),
    scenario_id: str | None = Form(default=None),
) -> ProcessResponse:
    filename = file.filename or ""
    if scenario_id and scenario_id not in SCENARIO_DATA:
        raise HTTPException(status_code=404, detail=f"Unknown scenario_id: {scenario_id}")
    if file.content_type not in {"application/pdf", "application/octet-stream"} and not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Upload a PDF file.")
    content = await file.read(MAX_PDF_BYTES + 1)
    if len(content) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds the 15 MB upload limit.")
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.")
    return process_invoice(data=content, filename=filename, scenario_id=scenario_id)


@app.post("/invoices/run-scenario/{scenario_id}", response_model=ProcessResponse)
def run_scenario(scenario_id: str) -> ProcessResponse:
    if scenario_id not in SCENARIO_DATA:
        raise HTTPException(status_code=404, detail=f"Unknown scenario_id: {scenario_id}")
    result = process_scenario(scenario_id)
    result.filename = SCENARIO_DATA[scenario_id]["filename"]
    return result


@app.get("/ledger", response_model=LedgerResponse)
def ledger() -> LedgerResponse:
    return get_ledger()
