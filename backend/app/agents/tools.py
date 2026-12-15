"""Phase 4 starter: fixed, parameterised tools for the compliance agent (SRS 5.3 / 6).
The LLM never writes free SQL; it can only call functions registered here."""
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.transaction import Transaction

MAX_ROWS = 100


def get_transactions_tool(db: Session, vendor_id: int | None = None, category: str | None = None,
                          date_from: date | None = None, date_to: date | None = None,
                          min_amount: Decimal | None = None, limit: int = 20) -> list[dict]:
    q = select(Transaction)
    if vendor_id is not None:
        q = q.where(Transaction.vendor_id == vendor_id)
    if category:
        q = q.where(Transaction.category == category)
    if date_from:
        q = q.where(Transaction.tx_date >= date_from)
    if date_to:
        q = q.where(Transaction.tx_date <= date_to)
    if min_amount is not None:
        q = q.where(Transaction.amount >= min_amount)
    rows = db.scalars(q.order_by(Transaction.tx_date.desc()).limit(max(1, min(limit, MAX_ROWS)))).all()
    return [{"id": r.id, "tx_ref": r.tx_ref, "amount": str(r.amount), "currency": r.currency,
             "date": r.tx_date.isoformat(), "category": r.category} for r in rows]


TOOL_REGISTRY = {"get_transactions": get_transactions_tool}
