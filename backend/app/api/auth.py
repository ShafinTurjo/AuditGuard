from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.auth import TokenResponse, UserOut
from app.security.jwt import create_access_token
from app.security.password import DUMMY_HASH, verify_password
from app.security.rate_limit import login_limiter
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/auth", tags=["Auth"])


def user_out(u: User) -> UserOut:
    return UserOut(id=u.id, email=u.email, full_name=u.full_name, is_active=u.is_active, role=u.role.name if u.role else None)


@router.post("/login", response_model=TokenResponse)
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    email = form_data.username.strip().lower()
    key = f"{request.client.host if request.client else 'unknown'}:{email}"
    login_limiter.check(key)

    user = db.scalar(select(User).where(User.email == email))
    password_ok = verify_password(form_data.password, user.hashed_password if user else DUMMY_HASH)
    if not user or not password_ok:
        login_limiter.fail(key)
        record_audit_log(db, None, "LOGIN_FAILED", "user", email[:150], {"email": email})
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password", headers={"WWW-Authenticate": "Bearer"})
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User account is inactive")

    login_limiter.reset(key)
    role_name = user.role.name
    token = create_access_token(subject=user.email, role=role_name, user_id=user.id)
    record_audit_log(db, user.id, "LOGIN", "user", str(user.id), {"email": user.email})
    db.commit()
    return TokenResponse(access_token=token, role=role_name, email=user.email, full_name=user.full_name)


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return user_out(current_user)
