from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), unique=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    role_level: Mapped[str] = mapped_column(String(50), default="Staff")
    expense_limit: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("10000.00"))
    currency: Mapped[str] = mapped_column(String(10), default="BDT")

    user = relationship("User", back_populates="employee")
    department = relationship("Department", back_populates="employees")
    expense_reports = relationship("ExpenseReport", back_populates="employee")
    transactions = relationship("Transaction", back_populates="employee")
