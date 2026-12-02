from __future__ import annotations

from difflib import SequenceMatcher

from app.fixtures import PRIOR_INVOICES, PURCHASE_ORDERS, VENDORS
from app.models import (
    CandidatePO,
    DuplicateCheck,
    ExtractedInvoice,
    MatchType,
    MatchingResult,
    PriorInvoice,
    PurchaseOrder,
)


def _normal(value: str | None) -> str:
    return "".join(char.lower() for char in (value or "") if char.isalnum())


def _vendor(invoice: ExtractedInvoice):
    name = _normal(invoice.vendor_name)
    return next(
        (
            vendor
            for vendor in VENDORS
            if name and (name in _normal(vendor.name) or _normal(vendor.name) in name)
        ),
        None,
    )


def _po_prior_amount(po: PurchaseOrder, prior: list[PriorInvoice]) -> float:
    return round(
        sum(
            invoice.amount
            for invoice in prior
            if invoice.po_number == po.po_number and invoice.status.upper() == "APPROVED"
        ),
        2,
    )


def _find_duplicate(invoice: ExtractedInvoice, vendor_id: str | None, prior: list[PriorInvoice]) -> DuplicateCheck:
    if vendor_id is None:
        return DuplicateCheck(exact_duplicate=False, possible_duplicate=False)
    exact: list[PriorInvoice] = []
    possible: list[PriorInvoice] = []
    for old in prior:
        if old.vendor_id != vendor_id or old.status.upper() not in {"APPROVED", "PENDING"}:
            continue
        if invoice.invoice_number and _normal(invoice.invoice_number) == _normal(old.invoice_number):
            exact.append(old)
            continue
        day_delta = abs((invoice.invoice_date - old.invoice_date).days) if invoice.invoice_date else 999
        current_amount = invoice.total
        amount_delta = (
            abs(current_amount - old.amount) / max(current_amount, old.amount, 1)
            if current_amount is not None
            else 1
        )
        id_similarity = SequenceMatcher(
            None, _normal(invoice.invoice_number), _normal(old.invoice_number)
        ).ratio()
        same_po = bool(invoice.po_number and invoice.po_number == old.po_number)
        if day_delta <= 14 and amount_delta <= 0.05 and (id_similarity >= 0.45 or same_po):
            possible.append(old)

    evidence = []
    matches = exact or possible
    for old in matches:
        evidence.append(
            f"{old.invoice_number}: same vendor, {old.invoice_date.isoformat()}, "
            f"${old.amount:,.2f}; current ID/amount/date similarity"
        )
    return DuplicateCheck(
        exact_duplicate=bool(exact),
        possible_duplicate=bool(possible) and not bool(exact),
        evidence=evidence,
        matched_invoice_numbers=[old.invoice_number for old in matches],
    )


def match_invoice(
    invoice: ExtractedInvoice,
    prior: list[PriorInvoice] | None = None,
) -> tuple[MatchingResult, bool]:
    prior_records = prior if prior is not None else PRIOR_INVOICES
    vendor = _vendor(invoice)
    vendor_approved = vendor.approved if vendor else False
    vendor_id = vendor.vendor_id if vendor else None
    vendor_pos = [po for po in PURCHASE_ORDERS if vendor_id and po.vendor_id == vendor_id]
    matched: PurchaseOrder | None = None
    match_type = MatchType.UNMATCHED
    inference_basis: list[str] = []
    score = 0.0

    if invoice.po_number:
        matched = next((po for po in PURCHASE_ORDERS if po.po_number == invoice.po_number), None)
        if matched and (vendor_id is None or matched.vendor_id == vendor_id):
            match_type = MatchType.EXPLICIT_PO
            score = 1.0
        else:
            matched = None
    elif vendor_pos:
        scored: list[tuple[float, PurchaseOrder, list[str]]] = []
        invoice_amount = invoice.total or invoice.subtotal or 0
        for po in vendor_pos:
            remaining = max(0, po.amount - _po_prior_amount(po, prior_records))
            amount_fit = max(0, 1 - abs(invoice_amount - remaining) / max(po.amount, 1))
            item_text = _normal(" ".join(line.description for line in invoice.lines))
            po_text = _normal(" ".join(line.description for line in po.lines))
            overlap = bool(item_text and any(token in po_text for token in (item_text[i : i + 5] for i in range(max(1, len(item_text) - 4)))))
            score = amount_fit * 0.7 + (0.3 if overlap else 0)
            basis = [
                f"vendor matches approved ledger vendor {vendor.name}",
                f"invoice amount ${invoice_amount:,.2f} compared with PO remaining ${remaining:,.2f}",
            ]
            if overlap:
                basis.append("bundled invoice description overlaps PO line-item descriptions")
            scored.append((score, po, basis))
        scored.sort(key=lambda item: item[0], reverse=True)
        if scored and scored[0][0] >= 0.45:
            score, matched, inference_basis = scored[0]
            match_type = MatchType.INFERRED_PO
        else:
            score = 0

    candidates = []
    for po in vendor_pos:
        approved_prior = _po_prior_amount(po, prior_records)
        remaining = round(max(0, po.amount - approved_prior), 2)
        candidates.append(
            CandidatePO(
                po_number=po.po_number,
                vendor_name=po.vendor_name,
                amount=po.amount,
                remaining_balance=remaining,
                inference_basis=inference_basis if matched and po.po_number == matched.po_number else [],
                score=score if matched and po.po_number == matched.po_number else 0,
            )
        )

    approved_prior_amount = _po_prior_amount(matched, prior_records) if matched else 0
    remaining_balance = (
        round(max(0, matched.amount - approved_prior_amount), 2) if matched else None
    )
    balance_math = (
        f"${matched.amount:,.2f} PO - ${approved_prior_amount:,.2f} prior approved = "
        f"${remaining_balance:,.2f} remaining"
        if matched
        else "No matched PO; remaining balance cannot be calculated."
    )
    return (
        MatchingResult(
            match_type=match_type,
            matched_po=matched,
            candidate_pos=candidates,
            approved_prior_amount=approved_prior_amount,
            remaining_balance=remaining_balance,
            balance_math=balance_math,
            duplicate_check=_find_duplicate(invoice, vendor_id, prior_records),
            inference_basis=inference_basis,
        ),
        vendor_approved,
    )
