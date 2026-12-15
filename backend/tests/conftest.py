import os

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["UPLOAD_DIR"] = "/tmp/fcc_test_uploads"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Department, Employee, Role, User  # noqa: E402
from app.security.password import hash_password  # noqa: E402
from app.security.rate_limit import login_limiter  # noqa: E402
from app.security.rbac import ROLE_DESCRIPTIONS, RoleName  # noqa: E402

PASSWORD = "Passw0rd!23"


@pytest.fixture()
def db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    login_limiter.reset()
    session = SessionLocal()
    roles = {}
    for r in RoleName:
        role = Role(name=r.value, description=ROLE_DESCRIPTIONS[r])
        session.add(role)
        session.flush()
        roles[r] = role
    users = {}
    for key, role in [("admin", RoleName.ADMIN), ("officer", RoleName.COMPLIANCE_OFFICER), ("auditor", RoleName.AUDITOR),
                      ("staff", RoleName.FINANCE_STAFF), ("staff2", RoleName.FINANCE_STAFF), ("exec", RoleName.EXECUTIVE)]:
        u = User(email=f"{key}@test.com", full_name=key.title(), hashed_password=hash_password(PASSWORD), role_id=roles[role].id)
        session.add(u)
        users[key] = u
    session.flush()
    dept = Department(name="Finance", monthly_budget=0)
    session.add(dept)
    session.flush()
    session.add(Employee(employee_code="EMP-001", user_id=users["staff"].id, department_id=dept.id, expense_limit=50000))
    session.add(Employee(employee_code="EMP-002", user_id=users["staff2"].id, department_id=dept.id, expense_limit=50000))
    session.commit()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db):
    with TestClient(app) as c:
        yield c


def auth(client: TestClient, key: str) -> dict:
    res = client.post("/api/v1/auth/login", data={"username": f"{key}@test.com", "password": PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def csv_upload(client, headers, content: str, name="tx.csv"):
    return client.post("/api/v1/ingest/transactions", headers=headers, files={"file": (name, content.encode(), "text/csv")})
