from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_pagination_params, require_roles
from app.models.finding import Finding, FindingComment
from app.models.user import User
from app.schemas.finding import CommentCreate, CommentOut, FindingCreate, FindingDetail, FindingOut, FindingUpdate
from app.security.rbac import RoleName
from app.services import finding_service
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/findings", tags=["Findings"])
readers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.AUDITOR, RoleName.FINANCE_STAFF)
participants = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.FINANCE_STAFF)
reviewers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER)


@router.get("/", response_model=list[FindingOut])
def list_findings(severity: str | None = None, status_: str | None = None, category: str | None = None,
                  pagination: dict = Depends(get_pagination_params), db: Session = Depends(get_db),
                  user: User = Depends(readers)):
    q = finding_service.scope_findings_query(db, user)
    if severity:
        q = q.where(Finding.severity == severity)
    if status_:
        q = q.where(Finding.status == status_)
    if category:
        q = q.where(Finding.category == category)
    q = q.order_by(Finding.id.desc()).offset(pagination["skip"]).limit(pagination["limit"])
    return db.scalars(q).all()


@router.post("/", response_model=FindingOut, status_code=status.HTTP_201_CREATED)
def create_finding(payload: FindingCreate, db: Session = Depends(get_db), user: User = Depends(reviewers)):
    return finding_service.create_finding(db, payload, user.id, source="manual")


@router.get("/{finding_id}", response_model=FindingDetail)
def get_finding(finding_id: int, db: Session = Depends(get_db), user: User = Depends(readers)):
    return finding_service.get_finding_for_user(db, user, finding_id)


@router.patch("/{finding_id}", response_model=FindingOut)
def update_finding(finding_id: int, payload: FindingUpdate, db: Session = Depends(get_db), user: User = Depends(participants)):
    finding = finding_service.get_finding_for_user(db, user, finding_id)
    return finding_service.update_finding(db, finding, user, payload)


@router.post("/{finding_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def add_comment(finding_id: int, payload: CommentCreate, db: Session = Depends(get_db), user: User = Depends(participants)):
    finding = finding_service.get_finding_for_user(db, user, finding_id)
    comment = FindingComment(finding_id=finding.id, author_id=user.id, body=payload.body)
    db.add(comment)
    db.flush()
    record_audit_log(db, user.id, "COMMENT_FINDING", "finding", str(finding.id), {"comment_id": comment.id})
    db.commit()
    db.refresh(comment)
    return comment
