from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.transaction import Transaction
from app.schemas.transaction import TransactionCreate
from app.services.audit_service import record_audit_log
from app.utils.validators import quantize_money


def normalize_money(amount: Decimal) -> Decimal:
    return quantize_money(amount)


def create_transaction_record(
    db: Session, payload: TransactionCreate, user_id: int, source_file: str = "manual_api",
    source_row: int | None = None, file_hash: str | None = None,
) -> Transaction:
    amount = normalize_money(payload.amount)
    if amount <= Decimal("0.00"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Amount must be greater than zero")
    ref = payload.tx_ref.strip()
    if db.scalar(select(Transaction.id).where(Transaction.tx_ref == ref)):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Transaction '{ref}' already exists")
    tx = Transaction(
        tx_ref=ref, tx_date=payload.tx_date, amount=amount, currency=payload.currency,
        category=payload.category.strip(), description=(payload.description or "").strip() or None,
        vendor_id=payload.vendor_id, employee_id=payload.employee_id, department_id=payload.department_id,
        source_file=source_file, source_row=source_row, file_hash=file_hash, ingested_by=user_id,
    )
    db.add(tx)
    db.flush()
    record_audit_log(db, user_id, "CREATE_TRANSACTION", "transaction", str(tx.id), {"tx_ref": tx.tx_ref})
    db.commit()
    db.refresh(tx)
    return tx
