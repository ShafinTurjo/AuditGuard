from pydantic import BaseModel, EmailStr, Field, field_validator

from app.security.rbac import ALL_ROLES


def _check_password(v: str) -> str:
    if len(v.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes")
    if v.lower() == v or v.upper() == v or not any(c.isdigit() for c in v):
        raise ValueError("Password needs upper-case, lower-case letters and a digit")
    return v


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    email: EmailStr
    full_name: str


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    is_active: bool
    role: str | None = None


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=10)
    role: str

    _pw = field_validator("password")(_check_password)

    @field_validator("role")
    @classmethod
    def _role(cls, v: str) -> str:
        if v not in ALL_ROLES:
            raise ValueError(f"role must be one of {ALL_ROLES}")
        return v


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    is_active: bool | None = None
    role: str | None = None
    password: str | None = Field(default=None, min_length=10)

    @field_validator("password")
    @classmethod
    def _pw(cls, v):
        return _check_password(v) if v is not None else v

    @field_validator("role")
    @classmethod
    def _role(cls, v):
        if v is not None and v not in ALL_ROLES:
            raise ValueError(f"role must be one of {ALL_ROLES}")
        return v
