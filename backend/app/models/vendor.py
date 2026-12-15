from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.security.crypto import EncryptedString


class Vendor(Base):
    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    normalized_name: Mapped[str | None] = mapped_column(String(200), index=True)
    # Sensitive identifiers are encrypted at rest; *_hash columns are keyed blind indexes for lookups.
    tax_id: Mapped[str | None] = mapped_column(EncryptedString())          # TIN
    tax_id_hash: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    vat_reg_no: Mapped[str | None] = mapped_column(EncryptedString())      # BIN
    bank_account: Mapped[str | None] = mapped_column(EncryptedString())
    is_approved: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    invoices = relationship("Invoice", back_populates="vendor")
    transactions = relationship("Transaction", back_populates="vendor")
