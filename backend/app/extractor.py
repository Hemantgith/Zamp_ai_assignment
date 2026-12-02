from __future__ import annotations

import io
import re
from datetime import date

from app.models import (
    ExtractedInvoice,
    ExtractionResult,
    ExtractionSource,
    FieldConfidence,
    InvoiceLine,
)

FIELD_NAMES = (
    "vendor_name",
    "invoice_number",
    "invoice_date",
    "currency",
    "po_number",
    "subtotal",
    "tax",
    "total",
    "tax_treatment",
    "lines",
)


def _read_pdf_text(data: bytes) -> tuple[str, ExtractionSource]:
    try:
        from pypdf import PdfReader

        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages).strip()
        if text:
            return text, ExtractionSource.NATIVE_TEXT
    except ImportError:
        pass
    except Exception as error:
        from pypdf.errors import PdfReadError

        if not isinstance(error, PdfReadError):
            raise

    try:
        import fitz
        import pytesseract
        from PIL import Image

        document = fitz.open(stream=data, filetype="pdf")
        text = "\n".join(
            pytesseract.image_to_string(
                Image.open(io.BytesIO(page.get_pixmap().tobytes("png")))
            )
            for page in document
        )
        if text.strip():
            return text.strip(), ExtractionSource.OCR
    except ImportError:
        pass
    except pytesseract.TesseractNotFoundError:
        pass
    return "", ExtractionSource.DETERMINISTIC_FALLBACK


def _money(text: str | None) -> float | None:
    if not text:
        return None
    cleaned = text.replace(",", "").replace("$", "").strip()
    try:
        return round(float(cleaned), 2)
    except ValueError:
        return None


def parse_text(text: str) -> ExtractedInvoice:
    def find(pattern: str) -> str | None:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        return match.group(1).strip() if match else None

    raw_date = find(r"(?:Invoice\s*Date|Date)\s*:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})")
    total = _money(find(r"(?:Total|Amount\s*Due)\s*:\s*\$?([0-9,]+(?:\.[0-9]{2})?)"))
    subtotal = _money(find(r"Subtotal\s*:\s*\$?([0-9,]+(?:\.[0-9]{2})?)"))
    tax = _money(find(r"Tax\s*:\s*\$?([0-9,]+(?:\.[0-9]{2})?)"))
    lines = []
    for match in re.finditer(
        r"Line\s*:\s*(.+?)\s+\|\s*Amount\s*:\s*\$?([0-9,]+(?:\.[0-9]{2})?)",
        text,
        re.IGNORECASE | re.MULTILINE,
    ):
        amount = _money(match.group(2))
        if amount is not None:
            lines.append(InvoiceLine(description=match.group(1).strip(), amount=amount))

    return ExtractedInvoice(
        vendor_name=find(r"Vendor\s*:\s*(.+)"),
        invoice_number=find(r"Invoice\s*(?:Number|No\.?)\s*:\s*([A-Z0-9][A-Z0-9-]+)"),
        invoice_date=date.fromisoformat(raw_date) if raw_date else None,
        currency=find(r"Currency\s*:\s*([A-Z]{3})") or ("USD" if "$" in text else None),
        po_number=find(r"PO\s*(?:Number|No\.?)\s*:\s*([A-Z0-9-]+)"),
        subtotal=subtotal,
        tax=tax,
        total=total,
        tax_treatment=find(r"Tax\s*Treatment\s*:\s*(.+)"),
        lines=lines,
    )


def _confidence(invoice: ExtractedInvoice, source: ExtractionSource) -> list[FieldConfidence]:
    values = invoice.model_dump()
    confidence = 0.96 if source == ExtractionSource.NATIVE_TEXT else 0.75
    return [
        FieldConfidence(
            field=name,
            confidence=confidence if values[name] not in (None, []) else 0,
            source=source,
            flag=None if values[name] not in (None, []) else "MISSING",
        )
        for name in FIELD_NAMES
    ]


def extract_pdf(data: bytes, fallback: ExtractedInvoice | None = None) -> ExtractionResult:
    text, source = _read_pdf_text(data)
    parsed = parse_text(text) if text else ExtractedInvoice()
    if fallback is not None:
        parsed_values = parsed.model_dump()
        fallback_values = fallback.model_dump()
        merged = {
            key: value if value is not None and value != [] else fallback_values[key]
            for key, value in parsed_values.items()
        }
        parsed = ExtractedInvoice.model_validate(merged)
        if not text:
            source = ExtractionSource.FIXTURE

    missing = [name for name in FIELD_NAMES if getattr(parsed, name) is None]
    ambiguous = []
    if parsed.po_number is None:
        ambiguous.append("po_number")
    if parsed.tax_treatment in {None, "EMBEDDED_OR_UNSPECIFIED", "UNKNOWN"}:
        ambiguous.append("tax_treatment")
    return ExtractionResult(
        source_method=source,
        text_excerpt=text[:1200],
        fields=parsed,
        field_confidence=_confidence(parsed, source),
        missing_fields=missing,
        ambiguous_fields=ambiguous,
    )


def extract_fixture(invoice: ExtractedInvoice) -> ExtractionResult:
    missing = [name for name in FIELD_NAMES if getattr(invoice, name) is None]
    ambiguous = []
    if invoice.po_number is None:
        ambiguous.append("po_number")
    if invoice.tax_treatment in {None, "EMBEDDED_OR_UNSPECIFIED", "UNKNOWN"}:
        ambiguous.append("tax_treatment")
    return ExtractionResult(
        source_method=ExtractionSource.FIXTURE,
        text_excerpt="Deterministic scenario fixture",
        fields=invoice,
        field_confidence=_confidence(invoice, ExtractionSource.FIXTURE),
        missing_fields=missing,
        ambiguous_fields=ambiguous,
    )
