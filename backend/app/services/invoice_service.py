import os
import uuid
from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.invoice import IngestedFile, Invoice
from app.models.vendor import Vendor
from app.schemas.invoice import InvoiceCreate
from app.services import ocr_service
from app.services.audit_service import record_audit_log
from app.utils.hashing import sha256_bytes
from app.utils.validators import parse_amount, parse_date, validate_currency_code

MAGIC = {"pdf": b"%PDF-", "png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8\xff"}


def sniff_kind(content: bytes) -> str | None:
    for kind, magic in MAGIC.items():
        if content.startswith(magic):
            return kind
    return None


def create_invoice_record(db: Session, payload: InvoiceCreate, user_id: int, **extra) -> Invoice:
    if not db.get(Vendor, payload.vendor_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vendor not found")
    invoice = Invoice(**payload.model_dump(), created_by=user_id, **extra)
    db.add(invoice)
    db.flush()
    record_audit_log(db, user_id, "CREATE_INVOICE", "invoice", str(invoice.id),
                     {"invoice_number": invoice.invoice_number, "total_amount": str(invoice.total_amount)})
    db.commit()
    db.refresh(invoice)
    return invoice


def ingest_invoice_file(db: Session, content: bytes, vendor_id: int, overrides: dict[str, str | None], user_id: int) -> Invoice:
    kind = sniff_kind(content)
    if kind is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unsupported file: only PDF, PNG or JPEG invoices are accepted")
    file_hash = sha256_bytes(content)
    if db.scalar(select(Invoice.id).where(Invoice.file_hash == file_hash)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Duplicate file detected: this invoice has already been ingested.")

    extracted = ocr_service.extract_invoice_fields(content, kind)
    merged = {**extracted, **{k: v for k, v in overrides.items() if v not in (None, "")}}
    missing = [k for k in ("invoice_number", "invoice_date", "total_amount") if not merged.get(k)]
    if missing:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={
            "message": f"Could not read {missing} from the file; supply them in the form",
            "extracted": extracted,
        })
    try:
        total = parse_amount(merged["total_amount"])
        vat = parse_amount(merged.get("vat_amount") or "0", allow_zero=True)
        subtotal = parse_amount(merged["subtotal"], allow_zero=True) if merged.get("subtotal") else max(total - vat, Decimal("0.00"))
        payload = InvoiceCreate(
            invoice_number=merged["invoice_number"].strip(), vendor_id=vendor_id,
            invoice_date=parse_date(merged["invoice_date"]), subtotal=subtotal, vat_amount=vat,
            tds_amount=parse_amount(merged.get("tds_amount") or "0", allow_zero=True), total_amount=total,
            currency=validate_currency_code(merged.get("currency") or settings.DEFAULT_CURRENCY),
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(exc), "extracted": extracted}) from exc

    folder = os.path.join(settings.UPLOAD_DIR, "invoices")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{uuid.uuid4().hex}.{kind}")  # never trust the client filename
    with open(path, "wb") as fh:
        fh.write(content)
    try:
        invoice = create_invoice_record(db, payload, user_id, file_path=path, file_hash=file_hash, ocr_extracted=extracted)
        db.add(IngestedFile(file_hash=file_hash, kind="invoice", filename=os.path.basename(path), rows_total=1,
                            rows_inserted=1, uploaded_by=user_id))
        db.commit()
        return invoice
    except Exception:
        db.rollback()
        os.remove(path)
        raise
