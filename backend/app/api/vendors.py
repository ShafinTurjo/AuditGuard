from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_pagination_params, require_roles
from app.models.user import User
from app.models.vendor import Vendor
from app.schemas.vendor import VendorCreate, VendorMatch, VendorOut, VendorUpdate
from app.security.crypto import blind_index
from app.security.rbac import RoleName
from app.services import vendor_service
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/vendors", tags=["Vendors"])
writers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.FINANCE_STAFF)
approvers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER)
readers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.AUDITOR, RoleName.FINANCE_STAFF)


@router.get("/", response_model=list[VendorOut])
def list_vendors(pagination: dict = Depends(get_pagination_params), db: Session = Depends(get_db), _: User = Depends(readers)):
    rows = db.scalars(select(Vendor).order_by(Vendor.name).offset(pagination["skip"]).limit(pagination["limit"]))
    return [vendor_service.to_out(v) for v in rows]


@router.get("/match", response_model=list[VendorMatch])
def match_vendors(name: str = Query(min_length=2), threshold: float = Query(default=0.75, ge=0.5, le=1.0),
                  db: Session = Depends(get_db), _: User = Depends(readers)):
    by_name, names = vendor_service.vendor_index(db)
    return vendor_service.find_similar(by_name, names, vendor_service.normalize_name(name), threshold)


@router.post("/", response_model=VendorOut, status_code=status.HTTP_201_CREATED)
def create_vendor(payload: VendorCreate, db: Session = Depends(get_db), user: User = Depends(writers)):
    if payload.is_approved and user.role.name not in (RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only Admin / Compliance Officer can approve vendors")
    return vendor_service.to_out(vendor_service.create_vendor_record(db, payload, user.id))


@router.patch("/{vendor_id}", response_model=VendorOut)
def update_vendor(vendor_id: int, payload: VendorUpdate, db: Session = Depends(get_db), user: User = Depends(approvers)):
    vendor = db.get(Vendor, vendor_id)
    if not vendor:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vendor not found")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        vendor.name, vendor.normalized_name = data["name"].strip(), vendor_service.normalize_name(data["name"])
    if "tax_id" in data:
        h = blind_index(data["tax_id"])
        if h and db.scalar(select(Vendor.id).where(Vendor.tax_id_hash == h, Vendor.id != vendor.id)):
            raise HTTPException(status.HTTP_409_CONFLICT, "A vendor with this TIN already exists")
        vendor.tax_id, vendor.tax_id_hash = data["tax_id"], h
    for field in ("vat_reg_no", "bank_account", "is_approved"):
        if field in data:
            setattr(vendor, field, data[field])
    record_audit_log(db, user.id, "UPDATE_VENDOR", "vendor", str(vendor.id), {"fields": sorted(data)})
    db.commit()
    db.refresh(vendor)
    return vendor_service.to_out(vendor)
