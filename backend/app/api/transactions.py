from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_pagination_params, require_roles
from app.models.employee import Employee
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.transaction import TransactionCreate, TransactionOut
from app.security.rbac import RoleName
from app.services.transaction_service import create_transaction_record

router = APIRouter(prefix="/transactions", tags=["Transactions"])
writers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.FINANCE_STAFF)
readers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.AUDITOR, RoleName.FINANCE_STAFF)


@router.get("/", response_model=list[TransactionOut])
def list_transactions(
    date_from: date | None = None, date_to: date | None = None, category: str | None = None,
    vendor_id: int | None = None, department_id: int | None = None, employee_id: int | None = None,
    min_amount: Decimal | None = Query(default=None, ge=0), max_amount: Decimal | None = Query(default=None, ge=0),
    pagination: dict = Depends(get_pagination_params), db: Session = Depends(get_db), user: User = Depends(readers),
):
    q = select(Transaction)
    if user.role.name == RoleName.FINANCE_STAFF:  # own submissions only
        emp_id = db.scalar(select(Employee.id).where(Employee.user_id == user.id))
        q = q.where(Transaction.employee_id == emp_id) if emp_id else q.where(Transaction.id < 0)
    filters = [
        (date_from, lambda v: Transaction.tx_date >= v), (date_to, lambda v: Transaction.tx_date <= v),
        (category, lambda v: Transaction.category == v), (vendor_id, lambda v: Transaction.vendor_id == v),
        (department_id, lambda v: Transaction.department_id == v), (employee_id, lambda v: Transaction.employee_id == v),
        (min_amount, lambda v: Transaction.amount >= v), (max_amount, lambda v: Transaction.amount <= v),
    ]
    for value, build in filters:
        if value is not None:
            q = q.where(build(value))
    q = q.order_by(Transaction.tx_date.desc(), Transaction.id.desc()).offset(pagination["skip"]).limit(pagination["limit"])
    return db.scalars(q).all()


@router.post("/", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_transaction(payload: TransactionCreate, db: Session = Depends(get_db), user: User = Depends(writers)):
    return create_transaction_record(db, payload, user.id)


@router.get("/{transaction_id}", response_model=TransactionOut)
def get_transaction(transaction_id: int, db: Session = Depends(get_db), user: User = Depends(readers)):
    tx = db.get(Transaction, transaction_id)
    if tx is not None and user.role.name == RoleName.FINANCE_STAFF:
        emp_id = db.scalar(select(Employee.id).where(Employee.user_id == user.id))
        if tx.employee_id != emp_id:
            tx = None
    if tx is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    return tx
