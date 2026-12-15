from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import require_roles
from app.models.user import User
from app.schemas.invoice import InvoiceOut
from app.schemas.transaction import TransactionCreate, TransactionUploadResponse
from app.security.rbac import RoleName
from app.services.ingestion_service import ingest_transactions_file, ingest_transactions_json
from app.services.invoice_service import ingest_invoice_file

router = APIRouter(prefix="/ingest", tags=["Ingestion"])
writers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.FINANCE_STAFF)


async def _read_bounded(file: UploadFile) -> bytes:
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"File exceeds {settings.MAX_UPLOAD_MB} MB")
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Empty file")
    return content


@router.post("/transactions", response_model=TransactionUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_transactions(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(writers)):
    if not file.filename or not file.filename.lower().endswith((".csv", ".xlsx")):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only CSV or XLSX files are supported")
    return ingest_transactions_file(db, await _read_bounded(file), file.filename, user.id)


@router.post("/transactions/json", response_model=TransactionUploadResponse, status_code=status.HTTP_201_CREATED)
def upload_transactions_json(rows: list[TransactionCreate], db: Session = Depends(get_db), user: User = Depends(writers)):
    if len(rows) > settings.MAX_INGEST_ROWS:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Too many rows")
    return ingest_transactions_json(db, [r.model_dump(mode="json") for r in rows], user.id)


@router.post("/invoices", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
async def upload_invoice(
    file: UploadFile = File(...), vendor_id: int = Form(...),
    invoice_number: str | None = Form(None), invoice_date: str | None = Form(None),
    subtotal: str | None = Form(None), vat_amount: str | None = Form(None), tds_amount: str | None = Form(None),
    total_amount: str | None = Form(None), currency: str | None = Form(None),
    db: Session = Depends(get_db), user: User = Depends(writers),
):
    content = await _read_bounded(file)
    overrides = {"invoice_number": invoice_number, "invoice_date": invoice_date, "subtotal": subtotal,
                 "vat_amount": vat_amount, "tds_amount": tds_amount, "total_amount": total_amount, "currency": currency}
    return ingest_invoice_file(db, content, vendor_id, overrides, user.id)
