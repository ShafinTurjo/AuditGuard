from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_pagination_params, require_roles
from app.models.invoice import Invoice
from app.models.user import User
from app.schemas.invoice import InvoiceCreate, InvoiceOut
from app.security.rbac import RoleName
from app.services.invoice_service import create_invoice_record

router = APIRouter(prefix="/invoices", tags=["Invoices"])
writers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.FINANCE_STAFF)
readers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.AUDITOR, RoleName.FINANCE_STAFF)


@router.get("/", response_model=list[InvoiceOut])
def list_invoices(vendor_id: int | None = None, pagination: dict = Depends(get_pagination_params),
                  db: Session = Depends(get_db), user: User = Depends(readers)):
    q = select(Invoice)
    if user.role.name == RoleName.FINANCE_STAFF:
        q = q.where(Invoice.created_by == user.id)
    if vendor_id is not None:
        q = q.where(Invoice.vendor_id == vendor_id)
    return db.scalars(q.order_by(Invoice.id.desc()).offset(pagination["skip"]).limit(pagination["limit"])).all()


@router.post("/", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_invoice(payload: InvoiceCreate, db: Session = Depends(get_db), user: User = Depends(writers)):
    return create_invoice_record(db, payload, user.id)


@router.get("/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: int, db: Session = Depends(get_db), user: User = Depends(readers)):
    inv = db.get(Invoice, invoice_id)
    if inv is None or (user.role.name == RoleName.FINANCE_STAFF and inv.created_by != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invoice not found")
    return inv
