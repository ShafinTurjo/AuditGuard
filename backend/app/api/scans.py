from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_roles
from app.models.user import User
from app.rules.engine import scan_range
from app.security.rbac import RoleName

router = APIRouter(prefix="/scans", tags=["Scans"])


class ScanRequest(BaseModel):
    date_from: date
    date_to: date


@router.post("/", status_code=status.HTTP_200_OK)
def run_scan(payload: ScanRequest, db: Session = Depends(get_db),
             user: User = Depends(require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER))):
    """Phase 2 hook: synchronous rule scan. Move to a Celery task before using on large ranges."""
    if payload.date_to < payload.date_from:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "date_to must be on or after date_from")
    return scan_range(db, payload.date_from, payload.date_to, user.id)
