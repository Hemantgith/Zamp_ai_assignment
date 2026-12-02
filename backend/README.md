# Invoice Processing — from PDF to Decision (Backend)

FastAPI and Pydantic v2 service for auditable invoice extraction, PO reconciliation, policy evaluation, and decisioning.

## Requirements

- Python 3.10+
- Tesseract is optional; OCR is attempted when `pymupdf` and `pytesseract` are installed. Native PDF text extraction and deterministic fallback do not require it.

## Run on Windows PowerShell

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts\generate_sample_pdfs.py
uvicorn app.main:app --reload
```

## Run on macOS/Linux

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/generate_sample_pdfs.py
uvicorn app.main:app --reload
```

API docs: <http://127.0.0.1:8000/docs>

## Endpoints

- `GET /health`
- `GET /scenarios`
- `POST /invoices/process` — multipart PDF upload; optional `scenario_id` form field provides deterministic fallback values.
- `POST /invoices/run-scenario/{scenario_id}` — run a seeded invoice without uploading a file.
- `GET /ledger` — vendor master, purchase orders, and prior invoices.

Generated sample PDFs are written to `fixtures/pdfs/`. The seeded scenarios include the happy path, valid and over-limit split installments, implied PO matching for bundled lines, ambiguous embedded tax, a near-duplicate resubmission, and an approved invoice from Fabrikam Industrial Supply.

## Tests

```powershell
python -m pytest
```

```bash
python -m pytest
```

Each decision response includes extraction source and field confidence, candidate PO and balance math, duplicate evidence, individual rule evaluations, reason codes, rationale, and ordered pipeline steps.
