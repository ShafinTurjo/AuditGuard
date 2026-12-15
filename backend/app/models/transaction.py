from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    tx_ref: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    tx_date: Mapped[date] = mapped_column(Date, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(10), default="BDT")
    category: Mapped[str] = mapped_column(String(100), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    vendor_id: Mapped[int | None] = mapped_column(ForeignKey("vendors.id"), index=True)
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), index=True)
    # data lineage (FR-ING-06): source file, row, time (created_at) and user
    source_file: Mapped[str | None] = mapped_column(String(255))
    source_row: Mapped[int | None]
    file_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    ingested_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    vendor = relationship("Vendor", back_populates="transactions")
    employee = relationship("Employee", back_populates="transactions")
    department = relationship("Department", back_populates="transactions")
    findings = relationship("Finding", back_populates="transaction")
    approvals = relationship("Approval", back_populates="transaction")
