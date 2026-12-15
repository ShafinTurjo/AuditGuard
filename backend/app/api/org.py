from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_pagination_params, require_roles
from app.models.department import Department
from app.models.employee import Employee
from app.models.user import User
from app.schemas.org import DepartmentCreate, DepartmentOut, EmployeeCreate, EmployeeOut
from app.security.rbac import RoleName
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["Organisation"])
readers = require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.AUDITOR, RoleName.FINANCE_STAFF)
admin_only = require_roles(RoleName.ADMIN)


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(db: Session = Depends(get_db), _: User = Depends(readers)):
    return db.scalars(select(Department).order_by(Department.name)).all()


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    if db.scalar(select(Department.id).where(Department.name == payload.name)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Department already exists")
    dept = Department(**payload.model_dump())
    db.add(dept)
    db.flush()
    record_audit_log(db, admin.id, "CREATE_DEPARTMENT", "department", str(dept.id), {"name": dept.name})
    db.commit()
    db.refresh(dept)
    return dept


@router.get("/employees", response_model=list[EmployeeOut])
def list_employees(pagination: dict = Depends(get_pagination_params), db: Session = Depends(get_db),
                   _: User = Depends(require_roles(RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.AUDITOR))):
    return db.scalars(select(Employee).order_by(Employee.id).offset(pagination["skip"]).limit(pagination["limit"])).all()


@router.post("/employees", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    if not db.get(Department, payload.department_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Department not found")
    if payload.user_id is not None and not db.get(User, payload.user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if db.scalar(select(Employee.id).where(Employee.employee_code == payload.employee_code)):
        raise HTTPException(status.HTTP_409_CONFLICT, "employee_code already exists")
    emp = Employee(**payload.model_dump())
    db.add(emp)
    db.flush()
    record_audit_log(db, admin.id, "CREATE_EMPLOYEE", "employee", str(emp.id), {"employee_code": emp.employee_code})
    db.commit()
    db.refresh(emp)
    return emp
