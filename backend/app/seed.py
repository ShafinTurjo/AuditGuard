"""Seed roles + demo data.  Usage:  python -m app.seed
Passwords come from SEED_PASSWORD, otherwise a random one is generated and printed ONCE."""
import os
import secrets
from pathlib import Path

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.db_setup import install_audit_triggers
from app.models import Department, Employee, Role, User, Vendor
from app.schemas.vendor import VendorCreate
from app.security.password import hash_password
from app.security.rbac import ROLE_DESCRIPTIONS, RoleName
from app.services.ingestion_service import ingest_transactions_file
from app.services.vendor_service import create_vendor_record

DEMO_USERS = [
    ("admin@company.com", "System Admin", RoleName.ADMIN),
    ("officer@company.com", "Compliance Officer", RoleName.COMPLIANCE_OFFICER),
    ("auditor@company.com", "External Auditor", RoleName.AUDITOR),
    ("staff@company.com", "Finance Staff", RoleName.FINANCE_STAFF),
    ("exec@company.com", "CFO", RoleName.EXECUTIVE),
]


def seed_data() -> None:
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        install_audit_triggers(conn)
    password = os.getenv("SEED_PASSWORD") or secrets.token_urlsafe(12) + "aA1"
    generated = not os.getenv("SEED_PASSWORD")
    db = SessionLocal()
    try:
        for role in RoleName:
            if not db.scalar(select(Role).where(Role.name == role.value)):
                db.add(Role(name=role.value, description=ROLE_DESCRIPTIONS[role]))
        db.commit()
        roles = {r.name: r.id for r in db.scalars(select(Role))}
        for email, name, role in DEMO_USERS:
            if not db.scalar(select(User).where(User.email == email)):
                db.add(User(email=email, full_name=name, hashed_password=hash_password(password), role_id=roles[role.value]))
        db.commit()

        dept = db.scalar(select(Department).where(Department.name == "Finance"))
        if not dept:
            dept = Department(name="Finance", monthly_budget=500000, currency="BDT")
            db.add(dept)
            db.commit()
        staff = db.scalar(select(User).where(User.email == "staff@company.com"))
        if not db.scalar(select(Employee).where(Employee.employee_code == "EMP-001")):
            db.add(Employee(employee_code="EMP-001", user_id=staff.id, department_id=dept.id, expense_limit=50000))
            db.commit()
        admin = db.scalar(select(User).where(User.email == "admin@company.com"))
        if not db.scalar(select(Vendor.id)):
            create_vendor_record(db, VendorCreate(name="Dhaka Office Supplies Ltd", tax_id="123456789012", is_approved=True), admin.id)
        sample = Path(__file__).resolve().parents[2] / "sample_data" / "transactions.csv"
        if not sample.exists():
            sample = Path("/app/sample_data/transactions.csv")
        if sample.exists():
            try:
                print("Sample ingest:", ingest_transactions_file(db, sample.read_bytes(), sample.name, admin.id).model_dump(exclude={"rejected_rows"}))
            except Exception as exc:  # already ingested on a previous run
                print("Sample ingest skipped:", getattr(exc, "detail", exc))
        print("Seed complete.")
        if generated:
            print(f"Demo password for all seeded users (shown once): {password}")
    finally:
        db.close()


if __name__ == "__main__":
    seed_data()
