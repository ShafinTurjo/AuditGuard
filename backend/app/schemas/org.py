from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    monthly_budget: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=18, decimal_places=2)
    currency: str = Field(default="BDT", min_length=3, max_length=3)


class DepartmentOut(DepartmentCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int


class EmployeeCreate(BaseModel):
    employee_code: str = Field(min_length=1, max_length=50)
    user_id: int | None = None
    department_id: int
    role_level: str = "Staff"
    expense_limit: Decimal = Field(default=Decimal("10000.00"), gt=0, max_digits=18, decimal_places=2)
    currency: str = Field(default="BDT", min_length=3, max_length=3)


class EmployeeOut(EmployeeCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
