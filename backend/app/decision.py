from __future__ import annotations

from app.models import Decision, DecisionStatus, ExtractedInvoice, MatchType, MatchingResult, RuleEvaluation


def decide(
    invoice: ExtractedInvoice,
    matching: MatchingResult,
    rules: list[RuleEvaluation],
    vendor_approved: bool,
) -> Decision:
    by_id = {rule.rule_id: rule for rule in rules}
    reasons: list[str] = []
    hard_reject = not vendor_approved or matching.duplicate_check.exact_duplicate
    if not vendor_approved:
        reasons.append("UNAPPROVED_VENDOR")
    if matching.duplicate_check.exact_duplicate:
        reasons.append("EXACT_DUPLICATE")
    if matching.duplicate_check.possible_duplicate:
        reasons.append("POSSIBLE_DUPLICATE")
    if matching.match_type == MatchType.UNMATCHED:
        reasons.append("PO_NOT_MATCHED")
    elif matching.match_type == MatchType.INFERRED_PO:
        reasons.append("INFERRED_PO_REQUIRES_CONFIRMATION")
    if by_id.get("remaining_po_balance") and not by_id["remaining_po_balance"].passed:
        reasons.append("EXCEEDS_REMAINING_PO_BALANCE")
    if by_id.get("po_amount_tolerance") and not by_id["po_amount_tolerance"].passed:
        reasons.append("PO_AMOUNT_VARIANCE")
    if by_id.get("tax_treatment_verified") and not by_id["tax_treatment_verified"].passed:
        reasons.append("TAX_TREATMENT_UNVERIFIED")
    if not by_id["required_fields"].passed:
        reasons.append("MISSING_CRITICAL_FIELDS")
    if by_id.get("currency_match") and not by_id["currency_match"].passed:
        reasons.append("CURRENCY_MISMATCH")

    if hard_reject:
        status = DecisionStatus.REJECT
    elif reasons or not all(rule.passed for rule in rules):
        status = DecisionStatus.NEEDS_REVIEW
    else:
        status = DecisionStatus.AUTO_APPROVE

    if not reasons:
        reasons.append("ALL_POLICY_CHECKS_PASSED")
    if status == DecisionStatus.AUTO_APPROVE:
        rationale = (
            f"Invoice {invoice.invoice_number} from {invoice.vendor_name} matches "
            f"{matching.matched_po.po_number if matching.matched_po else 'the procurement ledger'}; "
            "vendor, amount, balance, required-field, and duplicate checks passed."
        )
    else:
        descriptions = []
        if matching.match_type == MatchType.INFERRED_PO:
            descriptions.append("A likely PO was inferred; confirm the PO reference.")
        if "EXCEEDS_REMAINING_PO_BALANCE" in reasons:
            descriptions.append(
                f"The invoice total ${invoice.total or invoice.subtotal or 0:,.2f} exceeds "
                f"the remaining PO balance ${matching.remaining_balance or 0:,.2f}."
            )
        if "TAX_TREATMENT_UNVERIFIED" in reasons:
            descriptions.append("The raw post-tax and normalized pre-tax comparisons are shown, but tax treatment is unverified.")
        if "POSSIBLE_DUPLICATE" in reasons:
            descriptions.append("A similar recent invoice was found; verify it is not a resubmission.")
        if "MISSING_CRITICAL_FIELDS" in reasons:
            descriptions.append("One or more critical invoice fields are missing.")
        if "PO_NOT_MATCHED" in reasons:
            descriptions.append("No matching purchase order was found.")
        if "UNAPPROVED_VENDOR" in reasons:
            descriptions.append("The vendor is not approved in the vendor master.")
        rationale = " ".join(descriptions) or "One or more procurement policy checks require manual review."

    confidence = 0.95 if status == DecisionStatus.AUTO_APPROVE else 0.78 if status == DecisionStatus.NEEDS_REVIEW else 0.99
    risk = "LOW" if status == DecisionStatus.AUTO_APPROVE else "HIGH" if status == DecisionStatus.REJECT else "MEDIUM"
    return Decision(
        status=status,
        confidence=confidence,
        risk_level=risk,
        reason_codes=list(dict.fromkeys(reasons)),
        rationale=rationale,
    )
