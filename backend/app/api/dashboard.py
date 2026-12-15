from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_roles
from app.models.finding import Finding
from app.models.invoice import Invoice
from app.models.transaction import Transaction
from app.models.user import User
from app.models.vendor import Vendor
from app.security.rbac import RoleName

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])
viewers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.AUDITOR, RoleName.EXECUTIVE)


def _group(db: Session, col) -> dict[str, int]:
    return {k: v for k, v in db.execute(select(col, func.count(Finding.id)).group_by(col)).all()}


@router.get("/summary")
def get_dashboard_summary(db: Session = Depends(get_db), _: User = Depends(viewers)):
    by_status = _group(db, Finding.status)
    decided = sum(by_status.get(s, 0) for s in ("Confirmed", "Dismissed", "Escalated", "Resolved"))
    fp_rate = round(by_status.get("Dismissed", 0) / decided, 4) if decided else 0.0
    # amounts are summed per currency - adding BDT to USD would be meaningless
    amounts = {c: str(t or Decimal("0.00")) for c, t in
               db.execute(select(Transaction.currency, func.sum(Transaction.amount)).group_by(Transaction.currency)).all()}
    return {
        "total_transactions": db.scalar(select(func.count(Transaction.id))) or 0,
        "transaction_amount_by_currency": amounts,
        "total_invoices": db.scalar(select(func.count(Invoice.id))) or 0,
        "total_vendors": db.scalar(select(func.count(Vendor.id))) or 0,
        "total_findings": db.scalar(select(func.count(Finding.id))) or 0,
        "findings_by_severity": _group(db, Finding.severity),
        "findings_by_status": by_status,
        "findings_by_category": _group(db, Finding.category),
        "false_positive_rate": fp_rate,
    }
