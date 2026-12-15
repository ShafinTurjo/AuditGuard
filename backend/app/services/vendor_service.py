from difflib import SequenceMatcher

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.vendor import Vendor
from app.schemas.vendor import VendorCreate, VendorMatch, VendorOut
from app.security.crypto import blind_index, mask
from app.services.audit_service import record_audit_log

FUZZY_THRESHOLD = 0.88


def normalize_name(name: str) -> str:
    return " ".join(name.lower().strip().split())


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def find_similar(candidates: dict[str, int], names: dict[int, str], normalized: str,
                 threshold: float = FUZZY_THRESHOLD, limit: int = 5) -> list[VendorMatch]:
    """candidates: normalized_name -> id; names: id -> display name (FR-ING-05)."""
    scored = [(similarity(normalized, n), vid) for n, vid in candidates.items()]
    scored = sorted((s for s in scored if s[0] >= threshold), reverse=True)[:limit]
    return [VendorMatch(id=vid, name=names[vid], score=round(s, 3)) for s, vid in scored]


def vendor_index(db: Session) -> tuple[dict[str, int], dict[int, str]]:
    rows = db.execute(select(Vendor.id, Vendor.name, Vendor.normalized_name)).all()
    return ({r.normalized_name: r.id for r in rows if r.normalized_name}, {r.id: r.name for r in rows})


def to_out(v: Vendor) -> VendorOut:
    return VendorOut(
        id=v.id, name=v.name, normalized_name=v.normalized_name, is_approved=v.is_approved,
        tax_id_masked=mask(v.tax_id), vat_reg_no_masked=mask(v.vat_reg_no),
        bank_account_masked=mask(v.bank_account), created_at=v.created_at,
    )


def create_vendor_record(db: Session, payload: VendorCreate, actor_id: int) -> Vendor:
    normalized = normalize_name(payload.name)
    if db.scalar(select(Vendor.id).where(Vendor.normalized_name == normalized)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A vendor with this name already exists")
    tax_hash = blind_index(payload.tax_id)
    if tax_hash and db.scalar(select(Vendor.id).where(Vendor.tax_id_hash == tax_hash)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A vendor with this TIN already exists")
    vendor = Vendor(
        name=payload.name.strip(), normalized_name=normalized, tax_id=payload.tax_id, tax_id_hash=tax_hash,
        vat_reg_no=payload.vat_reg_no, is_approved=payload.is_approved, bank_account=payload.bank_account,
    )
    db.add(vendor)
    db.flush()
    record_audit_log(db, actor_id, "CREATE_VENDOR", "vendor", str(vendor.id), {"name": vendor.name})
    db.commit()
    db.refresh(vendor)
    return vendor
