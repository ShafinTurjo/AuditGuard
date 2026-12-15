import io
import json

import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.department import Department
from app.models.employee import Employee
from app.models.invoice import IngestedFile
from app.models.transaction import Transaction
from app.models.vendor import Vendor
from app.schemas.transaction import RejectedRow, TransactionUploadResponse
from app.services import vendor_service
from app.services.audit_service import record_audit_log
from app.utils.hashing import sha256_bytes
from app.utils.validators import parse_date, parse_positive_amount, validate_currency_code

REQUIRED_COLUMNS = {"tx_ref", "tx_date", "amount", "category"}
# optional: currency (default BDT), description, vendor (name), employee_code, department (name)


def _chunks(items: list, size: int = 5000):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def _check_not_ingested(db: Session, file_hash: str) -> None:
    if db.scalar(select(IngestedFile.id).where(IngestedFile.file_hash == file_hash,
                                               IngestedFile.kind == "transactions")):
        raise HTTPException(status.HTTP_409_CONFLICT, "Duplicate file detected: this file has already been ingested.")


def ingest_transactions_file(db: Session, file_bytes: bytes, filename: str, user_id: int) -> TransactionUploadResponse:
    file_hash = sha256_bytes(file_bytes)
    _check_not_ingested(db, file_hash)
    try:
        if filename.lower().endswith(".xlsx"):
            df = pd.read_excel(io.BytesIO(file_bytes), dtype=str, keep_default_na=False)
        else:
            df = pd.read_csv(io.BytesIO(file_bytes), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except Exception as exc:  # parser errors are user errors here
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Failed to parse tabular file: {exc}") from exc
    return ingest_dataframe(db, df, filename, file_hash, user_id)


def ingest_transactions_json(db: Session, rows: list[dict], user_id: int) -> TransactionUploadResponse:
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"), default=str).encode()
    file_hash = sha256_bytes(canonical)
    _check_not_ingested(db, file_hash)
    df = pd.DataFrame(rows).astype(str) if rows else pd.DataFrame()
    return ingest_dataframe(db, df, "api_batch.json", file_hash, user_id)


def ingest_dataframe(db: Session, df: pd.DataFrame, filename: str, file_hash: str, user_id: int) -> TransactionUploadResponse:
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Missing required columns: {sorted(missing)}")
    if len(df) > settings.MAX_INGEST_ROWS:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Too many rows (max {settings.MAX_INGEST_ROWS})")

    def cell(row, col: str) -> str:
        return str(row[col]).strip() if col in df.columns and row[col] is not None else ""

    employees = {e.employee_code: e for e in db.scalars(select(Employee))}
    departments = {d.name.lower(): d.id for d in db.scalars(select(Department))}
    vendor_by_name, vendor_names = vendor_service.vendor_index(db)

    refs = [str(r).strip() for r in df["tx_ref"]]
    existing_refs: set[str] = set()
    for chunk in _chunks([r for r in refs if r]):
        existing_refs.update(db.scalars(select(Transaction.tx_ref).where(Transaction.tx_ref.in_(chunk))))

    rejected: list[RejectedRow] = []
    to_insert: list[Transaction] = []
    seen_refs: set[str] = set()
    new_vendors = 0

    for idx, (_, row) in enumerate(df.iterrows()):
        row_number = idx + 2  # header is row 1
        try:
            tx_ref = cell(row, "tx_ref")
            if not tx_ref:
                raise ValueError("Missing tx_ref")
            if len(tx_ref) > 100:
                raise ValueError("tx_ref longer than 100 characters")
            if tx_ref in existing_refs or tx_ref in seen_refs:
                raise ValueError(f"Duplicate tx_ref '{tx_ref}'")
            tx_date = parse_date(cell(row, "tx_date"))
            amount = parse_positive_amount(cell(row, "amount"))
            currency = validate_currency_code(cell(row, "currency") or settings.DEFAULT_CURRENCY)
            category = cell(row, "category")
            if not category:
                raise ValueError("Missing category")

            employee_id = None
            code = cell(row, "employee_code")
            if code:
                emp = employees.get(code)
                if emp is None:
                    raise ValueError(f"Unknown employee_code '{code}'")
                employee_id = emp.id
            department_id = None
            dept = cell(row, "department")
            if dept:
                department_id = departments.get(dept.lower())
                if department_id is None:
                    raise ValueError(f"Unknown department '{dept}'")
            elif employee_id:
                department_id = employees[code].department_id

            vendor_id = None
            vname = cell(row, "vendor")
            if vname:
                norm = vendor_service.normalize_name(vname)
                vendor_id = vendor_by_name.get(norm)
                if vendor_id is None:
                    similar = vendor_service.find_similar(vendor_by_name, vendor_names, norm)
                    if similar:
                        raise ValueError(f"Vendor '{vname}' looks like existing vendor '{similar[0].name}' "
                                         f"(id {similar[0].id}); fix the name or create it explicitly")
                    vendor = Vendor(name=vname, normalized_name=norm, is_approved=False)
                    db.add(vendor)
                    db.flush()
                    vendor_id = vendor.id
                    vendor_by_name[norm] = vendor_id
                    vendor_names[vendor_id] = vname
                    new_vendors += 1

            seen_refs.add(tx_ref)
            to_insert.append(Transaction(
                tx_ref=tx_ref, tx_date=tx_date, amount=amount, currency=currency, category=category,
                description=cell(row, "description") or None, vendor_id=vendor_id, employee_id=employee_id,
                department_id=department_id, source_file=filename, source_row=row_number,
                file_hash=file_hash, ingested_by=user_id,
            ))
        except ValueError as exc:
            rejected.append(RejectedRow(row=row_number, reason=str(exc)))

    if not to_insert:
        db.rollback()  # discard vendors created for rows that were all rejected
    else:
        db.add_all(to_insert)
        db.add(IngestedFile(file_hash=file_hash, kind="transactions", filename=filename[:255],
                            rows_total=len(df), rows_inserted=len(to_insert), rows_rejected=len(rejected),
                            uploaded_by=user_id))
        record_audit_log(db, user_id, "INGEST_TRANSACTIONS", "file", file_hash[:16],
                         {"filename": filename, "inserted": len(to_insert), "rejected": len(rejected)})
        db.commit()

    return TransactionUploadResponse(
        file_hash=file_hash, filename=filename, total_rows=len(df), inserted=len(to_insert),
        rejected=len(rejected), new_vendors_created=new_vendors if to_insert else 0, rejected_rows=rejected[:500],
    )
