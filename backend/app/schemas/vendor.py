from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.utils.validators import digits_only, is_valid_bd_bin, is_valid_bd_tin


class VendorBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    tax_id: str | None = Field(default=None, max_length=50)
    vat_reg_no: str | None = Field(default=None, max_length=50)
    is_approved: bool = False
    bank_account: str | None = Field(default=None, max_length=100)

    @field_validator("tax_id")
    @classmethod
    def _tin(cls, v):
        if v in (None, ""):
            return None
        if not is_valid_bd_tin(v):
            raise ValueError("Invalid TIN: expected 10-12 digits")
        return digits_only(v)

    @field_validator("vat_reg_no")
    @classmethod
    def _bin(cls, v):
        if v in (None, ""):
            return None
        if not is_valid_bd_bin(v):
            raise ValueError("Invalid BIN: expected 9 or 13 digits")
        return digits_only(v)


class VendorCreate(VendorBase):
    pass


class VendorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    tax_id: str | None = Field(default=None, max_length=50)
    vat_reg_no: str | None = Field(default=None, max_length=50)
    is_approved: bool | None = None
    bank_account: str | None = Field(default=None, max_length=100)

    _tin = field_validator("tax_id")(VendorBase._tin.__func__)
    _bin = field_validator("vat_reg_no")(VendorBase._bin.__func__)


class VendorOut(BaseModel):
    """Sensitive identifiers are masked in API responses."""

    id: int
    name: str
    normalized_name: str | None = None
    tax_id_masked: str | None = None
    vat_reg_no_masked: str | None = None
    bank_account_masked: str | None = None
    is_approved: bool
    created_at: datetime


class VendorMatch(BaseModel):
    id: int
    name: str
    score: float
