"""Phase 2 starter: fixed rule checks (SRS 4.3). Limits come from the database (employee.expense_limit),
never from hard-coded constants (SRS section 9)."""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.invoice import Invoice
from app.models.transaction import Transaction
from app.schemas.finding import FindingCreate
from app.services.finding_service import create_finding, finding_exists


@dataclass
class RuleHit:
    rule_code: str
    severity: str
    category: str
    explanation: str
    recommended_action: str | None = None
    evidence: dict = field(default_factory=dict)


def _over_limit(tx: Transaction) -> RuleHit | None:  # FR-DET-02
    emp = tx.employee
    if emp and tx.currency == emp.currency and tx.amount > emp.expense_limit:
        ratio = tx.amount / emp.expense_limit
        return RuleHit("FR-DET-02", "High" if ratio >= 2 else "Medium", "policy_violation",
                       f"Transaction {tx.tx_ref} ({tx.amount} {tx.currency}) exceeds the employee limit of {emp.expense_limit}.",
                       "Request justification and approval evidence.",
                       {"amount": str(tx.amount), "limit": str(emp.expense_limit), "employee_code": emp.employee_code})
    return None


def _unapproved_vendor(tx: Transaction) -> RuleHit | None:  # FR-DET-07
    if tx.vendor is not None and not tx.vendor.is_approved:
        return RuleHit("FR-DET-07", "Medium", "policy_violation",
                       f"Transaction {tx.tx_ref} was paid to vendor '{tx.vendor.name}', which is not approved.",
                       "Verify the vendor and complete onboarding.", {"vendor_id": tx.vendor_id})
    return None


def scan_range(db: Session, date_from: date, date_to: date, actor_id: int | None) -> dict:
    txs = list(db.scalars(
        select(Transaction).where(Transaction.tx_date >= date_from, Transaction.tx_date <= date_to)
        .options(joinedload(Transaction.employee), joinedload(Transaction.vendor)).order_by(Transaction.id)
    ).unique())
    created = 0

    def emit(tx_id: int | None, inv_id: int | None, hit: RuleHit) -> None:
        nonlocal created
        if finding_exists(db, hit.rule_code, transaction_id=tx_id, invoice_id=inv_id):
            return  # idempotent: re-scans never duplicate findings
        create_finding(db, FindingCreate(
            transaction_id=tx_id, invoice_id=inv_id, severity=hit.severity, category=hit.category,
            explanation=hit.explanation, recommended_action=hit.recommended_action, evidence=hit.evidence),
            actor_id, source="rule", rule_code=hit.rule_code, commit=False)
        created += 1

    for tx in txs:
        for hit in (_over_limit(tx), _unapproved_vendor(tx)):
            if hit:
                emit(tx.id, None, hit)

    # FR-DET-01: same vendor + amount + date -> flag every later duplicate
    groups: dict[tuple, list[Transaction]] = defaultdict(list)
    for tx in txs:
        if tx.vendor_id:
            groups[(tx.vendor_id, tx.amount, tx.tx_date)].append(tx)
    for dup in groups.values():
        for later in dup[1:]:
            emit(later.id, None, RuleHit("FR-DET-01", "High", "duplicate",
                 f"Transaction {later.tx_ref} duplicates {dup[0].tx_ref} (same vendor, amount and date).",
                 "Confirm with the vendor and block double payment.",
                 {"original": dup[0].tx_ref, "amount": str(later.amount)}))

    # FR-DET-04: several payments just under the limit that together exceed it (same employee/vendor/day)
    split: dict[tuple, list[Transaction]] = defaultdict(list)
    for tx in txs:
        if tx.employee and tx.vendor_id and tx.amount <= tx.employee.expense_limit:
            split[(tx.employee_id, tx.vendor_id, tx.tx_date)].append(tx)
    for parts in split.values():
        limit = parts[0].employee.expense_limit
        total = sum((p.amount for p in parts), Decimal("0.00"))
        if len(parts) >= 2 and total > limit:
            for p in parts:
                emit(p.id, None, RuleHit("FR-DET-04", "High", "suspicious_pattern",
                     f"{len(parts)} payments to the same vendor on {p.tx_date} total {total}, above the {limit} limit.",
                     "Review for approval-limit avoidance.", {"parts": [x.tx_ref for x in parts], "total": str(total)}))

    # FR-DET-01 (invoices): same vendor + invoice number
    invs = db.scalars(select(Invoice).where(Invoice.invoice_date >= date_from, Invoice.invoice_date <= date_to)
                      .order_by(Invoice.id)).all()
    seen: dict[tuple, Invoice] = {}
    for inv in invs:
        key = (inv.vendor_id, inv.invoice_number.strip().lower())
        if key in seen:
            emit(None, inv.id, RuleHit("FR-DET-01", "High", "duplicate",
                 f"Invoice {inv.invoice_number} is a duplicate of invoice id {seen[key].id} for the same vendor.",
                 "Hold payment until verified.", {"original_invoice_id": seen[key].id}))
        else:
            seen[key] = inv

    db.commit()
    return {"transactions_scanned": len(txs), "invoices_scanned": len(invs), "findings_created": created}
