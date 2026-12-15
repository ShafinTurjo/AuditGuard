from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.finding import FeedbackLabel, Finding, FindingComment
from app.models.invoice import Invoice
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.finding import FindingCreate, FindingUpdate
from app.security.rbac import RoleName
from app.services.audit_service import record_audit_log

# FR-WF-02: New -> In Review -> Confirmed | Dismissed | Escalated | Resolved
VALID_TRANSITIONS: dict[str, set[str]] = {
    "New": {"In Review"},
    "In Review": {"Confirmed", "Dismissed", "Escalated"},
    "Confirmed": {"Escalated", "Resolved"},
    "Escalated": {"Confirmed", "Resolved"},
    "Dismissed": {"In Review"},  # reopen
    "Resolved": set(),
}


def create_finding(db: Session, payload: FindingCreate, actor_id: int | None, source: str = "manual",
                   rule_code: str | None = None, commit: bool = True) -> Finding:
    citations = [c.model_dump() for c in payload.citations]
    severity = payload.severity
    # FR-DET-16: an LLM finding without a citation is "unsupported" and can never be High/Critical.
    if source == "llm" and not citations and severity in ("High", "Critical"):
        severity = "Medium"
    finding = Finding(
        transaction_id=payload.transaction_id, invoice_id=payload.invoice_id, rule_code=rule_code, source=source,
        severity=severity, category=payload.category, status="New", explanation=payload.explanation,
        recommended_action=payload.recommended_action, citations=citations, evidence=payload.evidence,
        confidence=payload.confidence, is_supported=bool(citations) or source in ("rule", "stat"),
    )
    db.add(finding)
    db.flush()
    record_audit_log(db, actor_id, "CREATE_FINDING", "finding", str(finding.id),
                     {"severity": finding.severity, "category": finding.category, "source": source, "rule_code": rule_code})
    if commit:
        db.commit()
        db.refresh(finding)
    return finding


def finding_exists(db: Session, rule_code: str, transaction_id: int | None = None, invoice_id: int | None = None) -> bool:
    q = select(Finding.id).where(Finding.rule_code == rule_code)
    q = q.where(Finding.transaction_id == transaction_id) if transaction_id else q.where(Finding.invoice_id == invoice_id)
    return db.scalar(q.limit(1)) is not None


def scope_findings_query(db: Session, user: User):
    """Finance Staff only see findings on their own submissions (SRS 2.2)."""
    q = select(Finding)
    if user.role.name == RoleName.FINANCE_STAFF:
        emp_id = db.scalar(select(Employee.id).where(Employee.user_id == user.id))
        conds = [Invoice.created_by == user.id]
        if emp_id is not None:  # never compare to NULL: it would match findings that have no transaction
            conds.append(Transaction.employee_id == emp_id)
        q = (q.outerjoin(Transaction, Finding.transaction_id == Transaction.id)
              .outerjoin(Invoice, Finding.invoice_id == Invoice.id).where(or_(*conds)))
    return q


def get_finding_for_user(db: Session, user: User, finding_id: int) -> Finding:
    finding = db.scalar(scope_findings_query(db, user).where(Finding.id == finding_id))
    if finding is None:  # 404 (not 403) so out-of-scope ids are not revealed
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Finding not found")
    return finding


def update_finding(db: Session, finding: Finding, user: User, data: FindingUpdate) -> Finding:
    is_reviewer = user.role.name in (RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER)
    changes: dict = {}

    if not is_reviewer and (data.status is not None or data.assigned_to is not None):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only reviewers can change status or assignment")

    if data.status is not None and data.status != finding.status:
        if data.status not in VALID_TRANSITIONS[finding.status]:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                f"Invalid transition {finding.status} -> {data.status}. Allowed: {sorted(VALID_TRANSITIONS[finding.status])}")
        if data.status == "Dismissed" and not (data.comment and data.comment.strip()):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "A comment is required to dismiss a finding")
        changes["status"] = [finding.status, data.status]
        finding.status = data.status
        finding.reviewed_by, finding.reviewed_at = user.id, datetime.now(timezone.utc)
        if data.status in ("Confirmed", "Dismissed"):  # FR-WF-04 feedback loop
            db.add(FeedbackLabel(finding_id=finding.id, rule_code=finding.rule_code, reviewer_id=user.id,
                                 label="true_positive" if data.status == "Confirmed" else "false_positive"))
    if data.justification is not None:
        finding.justification = data.justification
        changes["justification"] = True
    if data.assigned_to is not None:
        finding.assigned_to = data.assigned_to
        changes["assigned_to"] = data.assigned_to
    if data.comment:
        db.add(FindingComment(finding_id=finding.id, author_id=user.id, body=data.comment))
        changes["comment"] = True
    if changes:
        record_audit_log(db, user.id, "UPDATE_FINDING", "finding", str(finding.id), changes)
    db.commit()
    db.refresh(finding)
    return finding
