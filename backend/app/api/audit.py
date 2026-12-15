from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_pagination_params, require_roles
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.audit import AuditLogOut
from app.security.rbac import RoleName
from app.services.audit_service import GENESIS_HASH
from app.utils.hashing import compute_audit_hash

router = APIRouter(prefix="/audit-log", tags=["Audit Log"])
viewers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.AUDITOR)


@router.get("/", response_model=list[AuditLogOut])
def list_audit_logs(entity_type: str | None = Query(default=None), action: str | None = Query(default=None),
                    pagination: dict = Depends(get_pagination_params), db: Session = Depends(get_db),
                    _: User = Depends(viewers)):
    q = select(AuditLog)
    if entity_type:
        q = q.where(AuditLog.entity_type == entity_type)
    if action:
        q = q.where(AuditLog.action == action)
    return db.scalars(q.order_by(AuditLog.id.desc()).offset(pagination["skip"]).limit(pagination["limit"])).all()


@router.get("/verify")
def verify_audit_chain(db: Session = Depends(get_db), _: User = Depends(viewers)):
    """Walk the chain in id order. Store `head_hash` externally (e.g. daily) to also detect tail truncation."""
    expected_prev, checked = GENESIS_HASH, 0
    for entry in db.execute(select(AuditLog).order_by(AuditLog.id.asc()).execution_options(yield_per=1000)).scalars():
        if entry.prev_hash != expected_prev:
            return {"valid": False, "broken_at_id": entry.id, "reason": "prev_hash mismatch", "entries_checked": checked}
        recalculated = compute_audit_hash(entry.prev_hash, entry.actor_id, entry.action, entry.entity_type,
                                          entry.entity_id, entry.details or {})
        if recalculated != entry.entry_hash:
            return {"valid": False, "broken_at_id": entry.id, "reason": "entry_hash mismatch", "entries_checked": checked}
        expected_prev, checked = entry.entry_hash, checked + 1
    return {"valid": True, "entries_checked": checked, "head_hash": expected_prev}
