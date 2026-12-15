import hashlib
import json
from typing import Any


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_safe(data: dict[str, Any] | None) -> dict[str, Any]:
    """Round-trip through JSON so the hashed form equals what the DB will return."""
    return json.loads(json.dumps(data or {}, default=str))


def compute_audit_hash(
    prev_hash: str,
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str,
    details: dict[str, Any] | None = None,
) -> str:
    payload = {
        "prev_hash": prev_hash,
        "actor_id": actor_id,
        "action": action,
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "details": details or {},
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
