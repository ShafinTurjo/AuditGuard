from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import user_out
from app.database import get_db
from app.dependencies import get_pagination_params, require_roles
from app.models.role import Role
from app.models.user import User
from app.schemas.auth import UserCreate, UserOut, UserUpdate
from app.security.password import hash_password
from app.security.rbac import RoleName
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/users", tags=["Users"])
admin_only = require_roles(RoleName.ADMIN)


def _role(db: Session, name: str) -> Role:
    role = db.scalar(select(Role).where(Role.name == name))
    if role is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Role '{name}' does not exist (run the seed script)")
    return role


@router.get("/", response_model=list[UserOut])
def list_users(pagination: dict = Depends(get_pagination_params), db: Session = Depends(get_db), _: User = Depends(admin_only)):
    rows = db.scalars(select(User).order_by(User.id).offset(pagination["skip"]).limit(pagination["limit"]))
    return [user_out(u) for u in rows]


@router.post("/", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    email = payload.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(email=email, full_name=payload.full_name.strip(), hashed_password=hash_password(payload.password),
                role_id=_role(db, payload.role).id)
    db.add(user)
    db.flush()
    record_audit_log(db, admin.id, "CREATE_USER", "user", str(user.id), {"email": email, "role": payload.role})
    db.commit()
    db.refresh(user)
    return user_out(user)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if user.id == admin.id and (payload.is_active is False or (payload.role and payload.role != RoleName.ADMIN)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot deactivate or demote your own account")
    changed: list[str] = []
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
        changed.append("full_name")
    if payload.is_active is not None:
        user.is_active = payload.is_active
        changed.append("is_active")
    if payload.role is not None:
        user.role_id = _role(db, payload.role).id
        changed.append("role")
    if payload.password is not None:
        user.hashed_password = hash_password(payload.password)
        changed.append("password")
    record_audit_log(db, admin.id, "UPDATE_USER", "user", str(user.id), {"fields": changed})
    db.commit()
    db.refresh(user)
    return user_out(user)
