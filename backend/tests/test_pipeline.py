from fastapi.testclient import TestClient

from app.fixtures import SCENARIO_DATA
from app.main import app
from app.service import process_scenario
from scripts.generate_sample_pdfs import _invoice_text, _make_pdf

client = TestClient(app)


def test_scenario_statuses_and_auditable_pipeline():
    for scenario_id, expected in SCENARIO_DATA.items():
        response = process_scenario(scenario_id)
        assert response.decision.status == expected["expected"]
        assert [step.name for step in response.pipeline] == [
            "extraction",
            "matching_and_reconciliation",
            "rule_evaluation",
            "decision",
        ]
        assert response.rules
        assert all(rule.reason for rule in response.rules)


def test_split_billing_reports_exact_remaining_balance_math():
    valid = process_scenario("split_po_partial_billing")
    assert valid.matching.remaining_balance == 6000
    assert valid.matching.balance_math == "$10,000.00 PO - $4,000.00 prior approved = $6,000.00 remaining"
    assert valid.decision.status == "AUTO_APPROVE"

    over = process_scenario("split_po_over_remaining_balance")
    rule = next(rule for rule in over.rules if rule.rule_id == "remaining_po_balance")
    assert rule.variance == 1500
    assert "exceeds remaining balance by $1,500.00" in rule.reason
    assert over.decision.status == "NEEDS_REVIEW"


def test_implied_po_is_explained_and_requires_review():
    response = process_scenario("implied_po_bundled_lines")
    assert response.matching.match_type == "INFERRED_PO"
    assert response.matching.matched_po.po_number == "PO-3001"
    assert response.matching.inference_basis
    assert "INFERRED_PO_REQUIRES_CONFIRMATION" in response.decision.reason_codes
    assert response.decision.status == "NEEDS_REVIEW"


def test_tax_comparison_shows_raw_and_normalized_variances():
    response = process_scenario("tax_embedded_tolerance")
    raw = next(rule for rule in response.rules if rule.rule_id == "tax_raw_total_comparison")
    normalized = next(rule for rule in response.rules if rule.rule_id == "tax_normalized_comparison")
    assert raw.variance == 0.08
    assert normalized.actual == "$5,000.00"
    assert normalized.variance == 0
    assert normalized.passed is True
    assert "TAX_TREATMENT_UNVERIFIED" in response.decision.reason_codes
    assert response.decision.status == "NEEDS_REVIEW"


def test_near_duplicate_reports_evidence():
    response = process_scenario("near_duplicate_resubmission")
    assert response.matching.duplicate_check.possible_duplicate is True
    assert response.matching.duplicate_check.matched_invoice_numbers == ["INV-203"]
    assert "POSSIBLE_DUPLICATE" in response.decision.reason_codes


def test_new_approved_vendor_scenario_matches_its_po():
    response = process_scenario("new_approved_vendor_invoice")
    assert response.extraction.fields.vendor_name == "Fabrikam Industrial Supply"
    assert response.matching.matched_po.po_number == "PO-6001"
    assert response.decision.status == "AUTO_APPROVE"


def test_api_health_scenarios_ledger_and_run_scenario():
    assert client.get("/health").json() == {"status": "ok"}
    assert len(client.get("/scenarios").json()) == len(SCENARIO_DATA)
    assert client.get("/ledger").status_code == 200
    assert client.post("/invoices/run-scenario/clean_approved_invoice").json()["decision"]["status"] == "AUTO_APPROVE"
    assert client.post("/invoices/run-scenario/not-a-scenario").status_code == 404


def test_pdf_upload_rejects_non_pdf():
    response = client.post(
        "/invoices/process",
        files={"file": ("invoice.txt", b"not a pdf", "text/plain")},
    )
    assert response.status_code in {400, 415}


def test_generated_sample_pdf_upload_extracts_itemized_lines():
    invoice = SCENARIO_DATA["clean_approved_invoice"]["invoice"]
    pdf = _make_pdf(_invoice_text(invoice))
    response = client.post(
        "/invoices/process",
        files={"file": ("clean.pdf", pdf, "application/pdf")},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["decision"]["status"] == "AUTO_APPROVE"
    assert result["extraction"]["source_method"] == "NATIVE_TEXT"
    assert len(result["extraction"]["fields"]["lines"]) == 2
