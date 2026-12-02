"""Generate self-contained, text-searchable invoice PDFs for each seeded scenario."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.fixtures import SCENARIO_DATA  # noqa: E402


def _escape_pdf(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _make_pdf(lines: list[str]) -> bytes:
    commands = ["BT", "/F1 11 Tf", "50 790 Td"]
    for index, line in enumerate(lines):
        if index:
            commands.append("0 -22 Td")
        commands.append(f"({_escape_pdf(line)}) Tj")
    commands.append("ET")
    stream = "\n".join(commands).encode("latin-1", errors="replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode())
        output.extend(body + b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(output)


def _invoice_text(invoice) -> list[str]:
    lines = [
        "INVOICE",
        f"Vendor: {invoice.vendor_name}",
        f"Invoice Number: {invoice.invoice_number}",
        f"Invoice Date: {invoice.invoice_date.isoformat() if invoice.invoice_date else ''}",
        f"Currency: {invoice.currency or ''}",
    ]
    if invoice.po_number:
        lines.append(f"PO Number: {invoice.po_number}")
    if invoice.tax_treatment:
        lines.append(f"Tax Treatment: {invoice.tax_treatment}")
    if invoice.subtotal is not None:
        lines.append(f"Subtotal: ${invoice.subtotal:.2f}")
    if invoice.tax is not None:
        lines.append(f"Tax: ${invoice.tax:.2f}")
    for item in invoice.lines:
        lines.append(f"Line: {item.description} | Amount: ${item.amount:.2f}")
    if invoice.total is not None:
        lines.append(f"Total: ${invoice.total:.2f}")
    return lines


def main() -> None:
    output_dir = ROOT / "fixtures" / "pdfs"
    output_dir.mkdir(parents=True, exist_ok=True)
    for data in SCENARIO_DATA.values():
        path = output_dir / data["filename"]
        path.write_bytes(_make_pdf(_invoice_text(data["invoice"])))
        print(f"Generated {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
