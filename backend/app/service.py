from __future__ import annotations

from app.decision import decide
from app.extractor import extract_fixture, extract_pdf
from app.fixtures import PRIOR_INVOICES, SCENARIO_DATA, VENDORS, get_scenario
from app.matcher import match_invoice
from app.models import (
    ExtractedInvoice,
    ExtractionResult,
    PipelineStep,
    ProcessResponse,
)
from app.rules_engine import evaluate_rules


def process_invoice(
    *,
    data: bytes | None = None,
    filename: str | None = None,
    scenario_id: str | None = None,
) -> ProcessResponse:
    fallback = get_scenario(scenario_id) if scenario_id else None
    if data is not None:
        extraction = extract_pdf(data, fallback=fallback)
    elif fallback is not None:
        extraction = extract_fixture(fallback)
    else:
        raise ValueError("Provide PDF data or a valid scenario_id.")

    matching, vendor_approved = match_invoice(extraction.fields, PRIOR_INVOICES)
    vendor = next(
        (candidate for candidate in VENDORS if candidate.name == extraction.fields.vendor_name),
        None,
    )
    rules = evaluate_rules(extraction.fields, matching, vendor_approved, vendor)
    decision = decide(extraction.fields, matching, rules, vendor_approved)

    pipeline = [
        PipelineStep(
            name="extraction",
            status="COMPLETE",
            summary=f"Extracted fields using {extraction.source_method.value}.",
            details=extraction.model_dump(mode="json"),
        ),
        PipelineStep(
            name="matching_and_reconciliation",
            status=matching.match_type.value,
            summary=matching.balance_math,
            details=matching.model_dump(mode="json"),
        ),
        PipelineStep(
            name="rule_evaluation",
            status="COMPLETE",
            summary=f"Evaluated {len(rules)} procurement rules.",
            details={"rules": [rule.model_dump(mode="json") for rule in rules]},
        ),
        PipelineStep(
            name="decision",
            status=decision.status.value,
            summary=decision.rationale,
            details=decision.model_dump(mode="json"),
        ),
    ]
    return ProcessResponse(
        scenario_id=scenario_id,
        filename=filename,
        extraction=extraction,
        matching=matching,
        rules=rules,
        decision=decision,
        pipeline=pipeline,
    )


def process_scenario(scenario_id: str) -> ProcessResponse:
    return process_invoice(scenario_id=scenario_id)
