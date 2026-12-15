from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.validators import validate_currency_code


class InvoiceCreate(BaseModel):
    invoice_number: str = Field(min_length=1, max_length=100)
    vendor_id: int
    invoice_date: date
    subtotal: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    vat_amount: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=18, decimal_places=2)
    tds_amount: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=18, decimal_places=2)
    total_amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: str = Field(default="BDT", min_length=3, max_length=3)

    @field_validator("currency")
    @classmethod
    def _cur(cls, v):
        return validate_currency_code(v)


class InvoiceOut(InvoiceCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    file_hash: str | None = None
    ocr_extracted: dict | None = None
    created_by: int | None = None
    created_at: datetime
