from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DecisionStatus(str, Enum):
    AUTO_APPROVE = "AUTO_APPROVE"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    REJECT = "REJECT"


class MatchType(str, Enum):
    EXPLICIT_PO = "EXPLICIT_PO"
    INFERRED_PO = "INFERRED_PO"
    UNMATCHED = "UNMATCHED"


class ExtractionSource(str, Enum):
    NATIVE_TEXT = "NATIVE_TEXT"
    OCR = "OCR"
    DETERMINISTIC_FALLBACK = "DETERMINISTIC_FALLBACK"
    FIXTURE = "FIXTURE"


class InvoiceLine(StrictModel):
    description: str
    quantity: float | None = None
    unit_price: float | None = None
    amount: float = Field(ge=0)


class ExtractedInvoice(StrictModel):
    vendor_name: str | None = None
    invoice_number: str | None = None
    invoice_date: date | None = None
    currency: str | None = None
    po_number: str | None = None
    subtotal: float | None = Field(default=None, ge=0)
    tax: float | None = Field(default=None, ge=0)
    total: float | None = Field(default=None, ge=0)
    tax_treatment: str | None = None
    lines: list[InvoiceLine] = Field(default_factory=list)


class FieldConfidence(StrictModel):
    field: str
    confidence: float = Field(ge=0, le=1)
    source: ExtractionSource
    flag: str | None = None


class ExtractionResult(StrictModel):
    source_method: ExtractionSource
    text_excerpt: str
    fields: ExtractedInvoice
    field_confidence: list[FieldConfidence]
    missing_fields: list[str]
    ambiguous_fields: list[str]


class Vendor(StrictModel):
    vendor_id: str
    name: str
    approved: bool
    currency: str = "USD"


class PurchaseOrder(StrictModel):
    po_number: str
    vendor_id: str
    vendor_name: str
    currency: str = "USD"
    amount: float = Field(ge=0)
    lines: list[InvoiceLine] = Field(default_factory=list)
    tax_treatment: str = "PRE_TAX"
    status: str = "OPEN"


class PriorInvoice(StrictModel):
    vendor_id: str
    vendor_name: str
    invoice_number: str
    invoice_date: date
    po_number: str | None = None
    amount: float = Field(ge=0)
    status: str


class CandidatePO(StrictModel):
    po_number: str
    vendor_name: str
    amount: float
    remaining_balance: float
    inference_basis: list[str] = Field(default_factory=list)
    score: float = Field(ge=0, le=1)


class DuplicateCheck(StrictModel):
    exact_duplicate: bool
    possible_duplicate: bool
    evidence: list[str] = Field(default_factory=list)
    matched_invoice_numbers: list[str] = Field(default_factory=list)


class MatchingResult(StrictModel):
    match_type: MatchType
    matched_po: PurchaseOrder | None = None
    candidate_pos: list[CandidatePO]
    approved_prior_amount: float
    remaining_balance: float | None = None
    balance_math: str
    duplicate_check: DuplicateCheck
    inference_basis: list[str] = Field(default_factory=list)


class RuleEvaluation(StrictModel):
    rule_id: str
    rule: str
    expected: Any
    actual: Any
    variance: float | None = None
    passed: bool
    reason: str


class PipelineStep(StrictModel):
    name: str
    status: str
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)


class Decision(StrictModel):
    status: DecisionStatus
    confidence: float = Field(ge=0, le=1)
    risk_level: str
    reason_codes: list[str]
    rationale: str


class ProcessResponse(StrictModel):
    scenario_id: str | None = None
    filename: str | None = None
    extraction: ExtractionResult
    matching: MatchingResult
    rules: list[RuleEvaluation]
    decision: Decision
    pipeline: list[PipelineStep]


class ScenarioSummary(StrictModel):
    scenario_id: str
    name: str
    description: str
    tests: str
    expected_status: DecisionStatus
    sample_filename: str


class LedgerResponse(StrictModel):
    vendors: list[Vendor]
    purchase_orders: list[PurchaseOrder]
    prior_invoices: list[PriorInvoice]
