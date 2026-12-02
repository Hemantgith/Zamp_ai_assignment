from __future__ import annotations

from datetime import date
from typing import Any

from app.models import (
    DecisionStatus,
    ExtractedInvoice,
    InvoiceLine,
    LedgerResponse,
    PriorInvoice,
    PurchaseOrder,
    ScenarioSummary,
    Vendor,
)

VENDORS = [
    Vendor(vendor_id="V-100", name="Northwind Office Supply", approved=True),
    Vendor(vendor_id="V-200", name="Contoso Cloud Services", approved=True),
    Vendor(vendor_id="V-300", name="Unlisted Parts Co.", approved=False),
    Vendor(vendor_id="V-400", name="Fabrikam Industrial Supply", approved=True),
]

PURCHASE_ORDERS = [
    PurchaseOrder(
        po_number="PO-1001",
        vendor_id="V-100",
        vendor_name="Northwind Office Supply",
        amount=5200,
        lines=[
            InvoiceLine(description="Office chairs", quantity=10, unit_price=320, amount=3200),
            InvoiceLine(description="Monitor arms", quantity=20, unit_price=100, amount=2000),
        ],
    ),
    PurchaseOrder(
        po_number="PO-2001",
        vendor_id="V-200",
        vendor_name="Contoso Cloud Services",
        amount=10000,
        lines=[InvoiceLine(description="Cloud platform services", amount=10000)],
    ),
    PurchaseOrder(
        po_number="PO-3001",
        vendor_id="V-100",
        vendor_name="Northwind Office Supply",
        amount=8000,
        lines=[
            InvoiceLine(description="Laptop docking stations", quantity=20, unit_price=250, amount=5000),
            InvoiceLine(description="USB-C adapters", quantity=60, unit_price=50, amount=3000),
        ],
    ),
    PurchaseOrder(
        po_number="PO-4001",
        vendor_id="V-100",
        vendor_name="Northwind Office Supply",
        amount=5000,
        lines=[InvoiceLine(description="Network equipment (pre-tax)", amount=5000)],
        tax_treatment="PRE_TAX",
    ),
    PurchaseOrder(
        po_number="PO-5001",
        vendor_id="V-200",
        vendor_name="Contoso Cloud Services",
        amount=2300,
        lines=[InvoiceLine(description="Monthly cloud services", amount=2300)],
    ),
    PurchaseOrder(
        po_number="PO-6001",
        vendor_id="V-400",
        vendor_name="Fabrikam Industrial Supply",
        amount=3600,
        lines=[
            InvoiceLine(description="Industrial safety gloves", quantity=100, unit_price=12, amount=1200),
            InvoiceLine(description="Protective hard hats", quantity=80, unit_price=30, amount=2400),
        ],
    ),
]

PRIOR_INVOICES = [
    PriorInvoice(
        vendor_id="V-200",
        vendor_name="Contoso Cloud Services",
        invoice_number="INV-4000",
        invoice_date=date(2026, 8, 15),
        po_number="PO-2001",
        amount=4000,
        status="APPROVED",
    ),
    PriorInvoice(
        vendor_id="V-200",
        vendor_name="Contoso Cloud Services",
        invoice_number="INV-203",
        invoice_date=date(2026, 11, 28),
        po_number="PO-5001",
        amount=2200,
        status="APPROVED",
    ),
]

SCENARIO_DATA: dict[str, dict[str, Any]] = {
    "clean_approved_invoice": {
        "name": "Clean approved invoice",
        "description": "Approved vendor, explicit PO, itemized lines and no duplicate.",
        "tests": "Happy path: exact PO and line totals within the 2% tolerance.",
        "filename": "clean_approved_invoice.pdf",
        "expected": DecisionStatus.AUTO_APPROVE,
        "invoice": ExtractedInvoice(
            vendor_name="Northwind Office Supply",
            invoice_number="INV-1001",
            invoice_date=date(2026, 11, 30),
            currency="USD",
            po_number="PO-1001",
            subtotal=5200,
            tax=0,
            total=5200,
            tax_treatment="NO_TAX",
            lines=[
                InvoiceLine(description="Office chairs", quantity=10, unit_price=320, amount=3200),
                InvoiceLine(description="Monitor arms", quantity=20, unit_price=100, amount=2000),
            ],
        ),
    },
    "split_po_partial_billing": {
        "name": "Split PO: valid second installment",
        "description": "A $4,000 approved installment leaves $6,000 on a $10,000 PO.",
        "tests": "Split billing: current $6,000 invoice exactly uses remaining balance.",
        "filename": "split_po_partial_billing.pdf",
        "expected": DecisionStatus.AUTO_APPROVE,
        "invoice": ExtractedInvoice(
            vendor_name="Contoso Cloud Services",
            invoice_number="INV-4002",
            invoice_date=date(2026, 11, 30),
            currency="USD",
            po_number="PO-2001",
            subtotal=6000,
            tax=0,
            total=6000,
            tax_treatment="NO_TAX",
            lines=[InvoiceLine(description="Cloud platform services installment 2", amount=6000)],
        ),
    },
    "split_po_over_remaining_balance": {
        "name": "Split PO: exceeds remaining balance",
        "description": "A $7,500 installment exceeds the $6,000 left on a $10,000 PO.",
        "tests": "Over-balance edge case: $10,000 - $4,000 = $6,000; invoice is $1,500 over.",
        "filename": "split_po_over_remaining_balance.pdf",
        "expected": DecisionStatus.NEEDS_REVIEW,
        "invoice": ExtractedInvoice(
            vendor_name="Contoso Cloud Services",
            invoice_number="INV-4003",
            invoice_date=date(2026, 11, 30),
            currency="USD",
            po_number="PO-2001",
            subtotal=7500,
            tax=0,
            total=7500,
            tax_treatment="NO_TAX",
            lines=[InvoiceLine(description="Cloud platform services installment 2", amount=7500)],
        ),
    },
    "implied_po_bundled_lines": {
        "name": "Implied PO with bundled lines",
        "description": "No PO is printed; one bundled line corresponds to an open itemized PO.",
        "tests": "PO inference from vendor, amount, and overlapping descriptions; route to review.",
        "filename": "implied_po_bundled_lines.pdf",
        "expected": DecisionStatus.NEEDS_REVIEW,
        "invoice": ExtractedInvoice(
            vendor_name="Northwind Office Supply",
            invoice_number="INV-3008",
            invoice_date=date(2026, 11, 29),
            currency="USD",
            po_number=None,
            subtotal=8000,
            tax=0,
            total=8000,
            tax_treatment="NO_TAX",
            lines=[InvoiceLine(description="Docking stations and USB-C adapters bundle", amount=8000)],
        ),
    },
    "tax_embedded_tolerance": {
        "name": "Tax-embedded tolerance boundary",
        "description": "A $5,000 pre-tax PO compares to a $5,400 invoice with ambiguous embedded tax.",
        "tests": "Show raw +8% variance and normalized pre-tax 0% variance; ambiguity requires review.",
        "filename": "tax_embedded_tolerance.pdf",
        "expected": DecisionStatus.NEEDS_REVIEW,
        "invoice": ExtractedInvoice(
            vendor_name="Northwind Office Supply",
            invoice_number="INV-5001",
            invoice_date=date(2026, 11, 30),
            currency="USD",
            po_number="PO-4001",
            subtotal=5000,
            tax=None,
            total=5400,
            tax_treatment="EMBEDDED_OR_UNSPECIFIED",
            lines=[InvoiceLine(description="Network equipment including applicable tax", amount=5400)],
        ),
    },
    "near_duplicate_resubmission": {
        "name": "Near-duplicate resubmission",
        "description": "A revised invoice ID, near-identical date, vendor and amount match an approved invoice.",
        "tests": "Heuristic duplicate check flags the prior INV-203 for manual review.",
        "filename": "near_duplicate_resubmission.pdf",
        "expected": DecisionStatus.NEEDS_REVIEW,
        "invoice": ExtractedInvoice(
            vendor_name="Contoso Cloud Services",
            invoice_number="INV-203-REV",
            invoice_date=date(2026, 11, 29),
            currency="USD",
            po_number="PO-5001",
            subtotal=2250,
            tax=0,
            total=2250,
            tax_treatment="NO_TAX",
            lines=[InvoiceLine(description="Monthly cloud services revised", amount=2250)],
        ),
    },
    "new_approved_vendor_invoice": {
        "name": "Fabrikam approved vendor invoice",
        "description": "Newly added approved vendor with a matching itemized purchase order.",
        "tests": "New vendor path: explicit PO, matching itemized lines, and sufficient balance.",
        "filename": "new_approved_vendor_invoice.pdf",
        "expected": DecisionStatus.AUTO_APPROVE,
        "invoice": ExtractedInvoice(
            vendor_name="Fabrikam Industrial Supply",
            invoice_number="FAB-INV-6001",
            invoice_date=date(2026, 11, 30),
            currency="USD",
            po_number="PO-6001",
            subtotal=3600,
            tax=0,
            total=3600,
            tax_treatment="NO_TAX",
            lines=[
                InvoiceLine(description="Industrial safety gloves", quantity=100, unit_price=12, amount=1200),
                InvoiceLine(description="Protective hard hats", quantity=80, unit_price=30, amount=2400),
            ],
        ),
    },
}


def scenario_summaries() -> list[ScenarioSummary]:
    return [
        ScenarioSummary(
            scenario_id=scenario_id,
            name=data["name"],
            description=data["description"],
            tests=data["tests"],
            expected_status=data["expected"],
            sample_filename=data["filename"],
        )
        for scenario_id, data in SCENARIO_DATA.items()
    ]


def get_scenario(scenario_id: str) -> ExtractedInvoice:
    return SCENARIO_DATA[scenario_id]["invoice"].model_copy(deep=True)


def get_ledger() -> LedgerResponse:
    return LedgerResponse(
        vendors=VENDORS,
        purchase_orders=PURCHASE_ORDERS,
        prior_invoices=PRIOR_INVOICES,
    )
