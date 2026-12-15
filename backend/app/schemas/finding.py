from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SeverityType = Literal["Low", "Medium", "High", "Critical"]
CategoryType = Literal["policy_violation", "tax_noncompliance", "duplicate", "suspicious_pattern"]
StatusType = Literal["New", "In Review", "Confirmed", "Dismissed", "Escalated", "Resolved"]
SourceType = Literal["rule", "stat", "llm", "manual"]


class CitationItem(BaseModel):
    doc_id: str
    clause: str
    excerpt: str


class FindingCreate(BaseModel):
    transaction_id: int | None = None
    invoice_id: int | None = None
    severity: SeverityType
    category: CategoryType
    explanation: str = Field(..., min_length=1)
    recommended_action: str | None = None
    citations: list[CitationItem] = Field(default_factory=list)
    evidence: dict = Field(default_factory=dict)
    confidence: Decimal = Field(default=Decimal("1.00"), ge=Decimal("0.00"), le=Decimal("1.00"),
                                max_digits=3, decimal_places=2)

    @model_validator(mode="after")
    def _needs_target(self):
        if self.transaction_id is None and self.invoice_id is None:
            raise ValueError("A finding must reference a transaction_id or an invoice_id")
        return self


class FindingUpdate(BaseModel):
    status: StatusType | None = None
    justification: str | None = Field(default=None, max_length=5000)
    assigned_to: int | None = None
    comment: str | None = Field(default=None, max_length=5000)


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    author_id: int | None
    body: str
    created_at: datetime


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    transaction_id: int | None
    invoice_id: int | None
    rule_code: str | None
    source: str
    severity: str
    category: str
    status: str
    explanation: str
    recommended_action: str | None
    citations: list[CitationItem]
    evidence: dict
    confidence: Decimal
    is_supported: bool
    justification: str | None
    assigned_to: int | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    created_at: datetime


class FindingDetail(FindingOut):
    comments: list[CommentOut] = []
