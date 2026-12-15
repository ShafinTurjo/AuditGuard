from fastapi import Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import User
from app.security.jwt import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Could not validate credentials", headers={"WWW-Authenticate": "Bearer"}
    )
    try:
        payload = decode_access_token(token)
    except ValueError:
        raise credentials_exception
    subject = payload.get("sub")
    if not subject:
        raise credentials_exception
    user = db.scalar(select(User).where(User.email == subject))
    if user is None or not user.is_active:
        raise credentials_exception
    return user


def require_roles(*allowed_roles: str):
    """Authorisation always uses the role stored in the DB, never the role claim inside the JWT."""
    allowed = {str(r) for r in allowed_roles}

    def _role_dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role is None or current_user.role.name not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions for this action")
        return current_user

    return _role_dependency


def get_pagination_params(
    skip: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=500)
) -> dict[str, int]:
    return {"skip": skip, "limit": limit}
