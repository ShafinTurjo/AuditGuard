from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.validators import validate_currency_code


class TransactionBase(BaseModel):
    tx_ref: str = Field(..., min_length=1, max_length=100)
    tx_date: date
    amount: Decimal = Field(..., gt=Decimal("0.00"), max_digits=18, decimal_places=2)
    currency: str = Field(default="BDT", min_length=3, max_length=3)
    category: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    vendor_id: int | None = None
    employee_id: int | None = None
    department_id: int | None = None

    @field_validator("currency")
    @classmethod
    def _cur(cls, v: str) -> str:
        return validate_currency_code(v)


class TransactionCreate(TransactionBase):
    pass


class TransactionOut(TransactionBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source_file: str | None = None
    source_row: int | None = None
    file_hash: str | None = None
    ingested_by: int | None = None
    created_at: datetime


class RejectedRow(BaseModel):
    row: int
    reason: str


class TransactionUploadResponse(BaseModel):
    file_hash: str
    filename: str
    total_rows: int
    inserted: int
    rejected: int
    new_vendors_created: int = 0
    rejected_rows: list[RejectedRow] = []
