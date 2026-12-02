from __future__ import annotations

from app.models import (
    ExtractedInvoice,
    MatchType,
    MatchingResult,
    RuleEvaluation,
    Vendor,
)

AMOUNT_TOLERANCE = 0.02


def evaluate_rules(
    invoice: ExtractedInvoice,
    matching: MatchingResult,
    vendor_approved: bool,
    vendor: Vendor | None,
) -> list[RuleEvaluation]:
    total = invoice.total if invoice.total is not None else invoice.subtotal
    po = matching.matched_po
    records: list[RuleEvaluation] = [
        RuleEvaluation(
            rule_id="vendor_approved",
            rule="Vendor is approved",
            expected=True,
            actual=vendor_approved,
            passed=vendor_approved,
            reason="Vendor is present and approved." if vendor_approved else "Vendor is unknown or not approved.",
        ),
        RuleEvaluation(
            rule_id="required_fields",
            rule="Critical invoice fields are present",
            expected=["invoice_number", "invoice_date", "currency", "total"],
            actual={
                "invoice_number": invoice.invoice_number,
                "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
                "currency": invoice.currency,
                "total": invoice.total,
            },
            passed=all([invoice.invoice_number, invoice.invoice_date, invoice.currency, invoice.total is not None]),
            reason="All critical fields are available." if all([invoice.invoice_number, invoice.invoice_date, invoice.currency, invoice.total is not None]) else "One or more critical invoice fields are missing.",
        ),
        RuleEvaluation(
            rule_id="po_match",
            rule="Purchase order is matched explicitly",
            expected=MatchType.EXPLICIT_PO.value,
            actual=matching.match_type.value,
            passed=matching.match_type == MatchType.EXPLICIT_PO,
            reason=(
                "PO reference matched the ledger."
                if matching.match_type == MatchType.EXPLICIT_PO
                else "PO was inferred; human confirmation is required."
                if matching.match_type == MatchType.INFERRED_PO
                else "No matching PO was found."
            ),
        ),
    ]

    if po is not None and total is not None:
        remaining = matching.remaining_balance or 0
        comparison_amount = remaining if matching.approved_prior_amount > 0 else po.amount
        raw_variance = round((total - comparison_amount) / comparison_amount, 6) if comparison_amount else None
        records.append(
            RuleEvaluation(
                rule_id="po_amount_tolerance",
                rule="Invoice total is within PO amount tolerance",
                expected=f"within {AMOUNT_TOLERANCE:.0%} of ${comparison_amount:,.2f} "
                f"{'remaining balance' if matching.approved_prior_amount > 0 else 'PO value'}",
                actual=f"${total:,.2f}",
                variance=raw_variance,
                passed=abs(raw_variance or 0) <= AMOUNT_TOLERANCE,
                reason=(
                    f"Invoice variance against comparison amount: {raw_variance:+.2%}."
                    if raw_variance is not None
                    else "Comparison amount is zero."
                ),
            )
        )
        balance_variance = round(total - remaining, 2)
        records.append(
            RuleEvaluation(
                rule_id="remaining_po_balance",
                rule="Invoice does not exceed remaining PO balance",
                expected=f"at most ${remaining:,.2f} remaining",
                actual=f"${total:,.2f}",
                variance=balance_variance,
                passed=total <= remaining,
                reason=(
                    f"Invoice is ${abs(balance_variance):,.2f} under the remaining balance."
                    if balance_variance <= 0
                    else f"Invoice exceeds remaining balance by ${balance_variance:,.2f}."
                ),
            )
        )
        if invoice.lines:
            lines_total = round(sum(line.amount for line in invoice.lines), 2)
            line_variance = round((lines_total - total) / total, 6) if total else None
            records.append(
                RuleEvaluation(
                    rule_id="invoice_line_reconciliation",
                    rule="Extracted invoice lines reconcile to invoice total",
                    expected=f"within {AMOUNT_TOLERANCE:.0%} of ${total:,.2f}",
                    actual=f"${lines_total:,.2f}",
                    variance=line_variance,
                    passed=line_variance is not None and abs(line_variance) <= AMOUNT_TOLERANCE,
                    reason=(
                        f"Line sum differs from invoice total by {line_variance:+.2%}."
                        if line_variance is not None
                        else "Invoice total is zero; line reconciliation cannot be calculated."
                    ),
                )
            )
            po_lines_total = round(sum(line.amount for line in po.lines), 2)
            po_line_variance = (
                round((lines_total - comparison_amount) / comparison_amount, 6)
                if comparison_amount
                else None
            )
            records.append(
                RuleEvaluation(
                    rule_id="po_line_reconciliation",
                    rule="Invoice line amounts reconcile to PO value or remaining balance",
                    expected=f"within {AMOUNT_TOLERANCE:.0%} of ${comparison_amount:,.2f}",
                    actual=f"${lines_total:,.2f} (PO lines total ${po_lines_total:,.2f})",
                    variance=po_line_variance,
                    passed=po_line_variance is not None and abs(po_line_variance) <= AMOUNT_TOLERANCE,
                    reason=(
                        f"Invoice line sum variance against PO comparison amount: {po_line_variance:+.2%}."
                        if po_line_variance is not None
                        else "Comparison amount is zero; line reconciliation cannot be calculated."
                    ),
                )
            )

        if invoice.tax_treatment in {"EMBEDDED_OR_UNSPECIFIED", "UNKNOWN"}:
            normalized = invoice.subtotal
            if normalized is None and invoice.tax is not None:
                normalized = max(0, total - invoice.tax)
            normalized_variance = (
                round((normalized - po.amount) / po.amount, 6)
                if normalized is not None and po.amount
                else None
            )
            records.extend(
                [
                    RuleEvaluation(
                        rule_id="tax_raw_total_comparison",
                        rule="Raw invoice total compared to pre-tax PO",
                        expected=f"within {AMOUNT_TOLERANCE:.0%} of ${po.amount:,.2f}",
                        actual=f"${total:,.2f}",
                        variance=raw_variance,
                        passed=abs(raw_variance or 0) <= AMOUNT_TOLERANCE,
                        reason="Raw comparison includes any embedded tax.",
                    ),
                    RuleEvaluation(
                        rule_id="tax_normalized_comparison",
                        rule="Normalized pre-tax amount compared to PO",
                        expected=f"within {AMOUNT_TOLERANCE:.0%} of ${po.amount:,.2f}",
                        actual=f"${normalized:,.2f}" if normalized is not None else "Not available",
                        variance=normalized_variance,
                        passed=normalized_variance is not None and abs(normalized_variance) <= AMOUNT_TOLERANCE,
                        reason=(
                            "Normalized pre-tax value is within tolerance."
                            if normalized_variance is not None and abs(normalized_variance) <= AMOUNT_TOLERANCE
                            else "Pre-tax value cannot be verified from the invoice."
                            if normalized is None
                            else "Normalized pre-tax value is outside tolerance."
                        ),
                    ),
                    RuleEvaluation(
                        rule_id="tax_treatment_verified",
                        rule="Tax treatment is explicitly verified",
                        expected="unambiguous tax treatment and a tax amount or pre-tax subtotal",
                        actual={
                            "tax_treatment": invoice.tax_treatment,
                            "subtotal": invoice.subtotal,
                            "tax": invoice.tax,
                            "po_tax_treatment": po.tax_treatment,
                        },
                        passed=(
                            invoice.tax_treatment not in {"EMBEDDED_OR_UNSPECIFIED", "UNKNOWN", None}
                            and (invoice.subtotal is not None or invoice.tax is not None)
                        ),
                        reason=(
                            "Invoice provides a verifiable pre-tax/tax split."
                            if invoice.tax_treatment not in {"EMBEDDED_OR_UNSPECIFIED", "UNKNOWN", None}
                            and (invoice.subtotal is not None or invoice.tax is not None)
                            else "Tax is embedded or unspecified; confirm tax treatment."
                        ),
                    ),
                ]
            )

    records.append(
        RuleEvaluation(
            rule_id="duplicate_check",
            rule="Invoice is not a duplicate or near-duplicate",
            expected="no exact or possible duplicate",
            actual={
                "exact_duplicate": matching.duplicate_check.exact_duplicate,
                "possible_duplicate": matching.duplicate_check.possible_duplicate,
                "evidence": matching.duplicate_check.evidence,
            },
            passed=not matching.duplicate_check.exact_duplicate and not matching.duplicate_check.possible_duplicate,
            reason="No duplicate evidence found." if not matching.duplicate_check.evidence else "; ".join(matching.duplicate_check.evidence),
        )
    )
    if vendor is not None and invoice.currency:
        records.append(
            RuleEvaluation(
                rule_id="currency_match",
                rule="Invoice currency matches vendor ledger currency",
                expected=vendor.currency,
                actual=invoice.currency,
                passed=vendor.currency == invoice.currency,
                reason="Currency matches." if vendor.currency == invoice.currency else "Currency differs from vendor ledger currency.",
            )
        )
    return records
