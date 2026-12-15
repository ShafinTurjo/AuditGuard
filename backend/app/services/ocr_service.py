"""Best-effort invoice field extraction (FR-ING-02).

Text coming out of invoices is UNTRUSTED (SRS prompt-injection rule): it is only ever matched by
fixed regexes here and is never executed, interpolated into queries, or sent to an LLM from this module.
Results are drafts; users can override every field when uploading (human correction path)."""
import io
import re

from app.config import settings

_NUM = r"([\d,]+(?:\.\d{1,2})?)"
_PATTERNS = {
    "invoice_number": re.compile(r"invoice\s*(?:no\.?|number|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-/]{2,40})", re.I),
    "invoice_date": re.compile(r"(?:invoice\s*)?date\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{4})", re.I),
    "subtotal": re.compile(r"sub\s*-?\s*total[^\d\n]{0,20}" + _NUM, re.I),
    "vat_amount": re.compile(r"(?:vat|value\s+added\s+tax)[^\n]*?([\d,]+\.\d{2})", re.I),
    "total_amount": re.compile(r"\b(?:grand\s+)?total(?:\s+amount)?[^\d\n]{0,20}" + _NUM, re.I),
}


def extract_text(content: bytes, kind: str) -> str:
    try:
        if kind == "pdf":
            import pdfplumber

            with pdfplumber.open(io.BytesIO(content)) as pdf:
                return "\n".join((p.extract_text() or "") for p in pdf.pages[:10])
        import pytesseract  # optional dependency
        from PIL import Image

        return pytesseract.image_to_string(Image.open(io.BytesIO(content)), lang=settings.OCR_LANGS)
    except Exception:
        return ""


def parse_invoice_fields(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for key, pattern in _PATTERNS.items():
        m = pattern.search(text or "")
        if m:
            found[key] = m.group(1).strip()
    return found


def extract_invoice_fields(content: bytes, kind: str) -> dict[str, str]:
    return parse_invoice_fields(extract_text(content, kind))
