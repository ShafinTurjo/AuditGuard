from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.utils.hashing import compute_audit_hash, json_safe

GENESIS_HASH = "0" * 64
_AUDIT_LOCK_ID = 727001


def record_audit_log(
    db: Session,
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str,
    details: dict | None = None,
) -> AuditLog:
    """Append a hash-chained entry. Does NOT commit: the caller commits once so the business
    change and its audit entry are atomic. On PostgreSQL a transaction-scoped advisory lock
    serialises writers so the chain can never fork."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": _AUDIT_LOCK_ID})
    clean_details = json_safe(details)
    last = db.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    prev_hash = last.entry_hash if last else GENESIS_HASH
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=clean_details,
        prev_hash=prev_hash,
        entry_hash=compute_audit_hash(prev_hash, actor_id, action, entity_type, str(entity_id), clean_details),
    )
    db.add(entry)
    db.flush()
    return entry
