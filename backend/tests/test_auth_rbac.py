from tests.conftest import PASSWORD, auth, csv_upload

V1 = "/api/v1"


def test_login_me_and_audit(client):
    h = auth(client, "admin")
    me = client.get(f"{V1}/auth/me", headers=h).json()
    assert me["role"] == "Admin"
    logs = client.get(f"{V1}/audit-log/", headers=h).json()
    assert any(l["action"] == "LOGIN" for l in logs)


def test_bad_password_and_rate_limit(client):
    for _ in range(5):
        assert client.post(f"{V1}/auth/login", data={"username": "admin@test.com", "password": "wrong"}).status_code == 401
    # locked even with the right password
    assert client.post(f"{V1}/auth/login", data={"username": "admin@test.com", "password": PASSWORD}).status_code == 429


def test_unauthenticated_and_inactive(client, db):
    assert client.get(f"{V1}/dashboard/summary").status_code == 401
    h = auth(client, "staff2")
    from app.models import User
    db.query(User).filter(User.email == "staff2@test.com").update({"is_active": False})
    db.commit()
    assert client.get(f"{V1}/auth/me", headers=h).status_code == 401


def test_role_matrix(client):
    admin, auditor, staff, exec_ = (auth(client, k) for k in ("admin", "auditor", "staff", "exec"))
    assert client.get(f"{V1}/users/", headers=admin).status_code == 200
    assert client.get(f"{V1}/users/", headers=staff).status_code == 403
    assert client.get(f"{V1}/dashboard/summary", headers=exec_).status_code == 200
    assert client.get(f"{V1}/dashboard/summary", headers=staff).status_code == 403
    assert client.get(f"{V1}/audit-log/", headers=auditor).status_code == 200
    assert client.get(f"{V1}/audit-log/", headers=exec_).status_code == 403
    assert csv_upload(client, auditor, "tx_ref,tx_date,amount,category\nA,2026-01-01,10,Meals").status_code == 403
    assert client.get(f"{V1}/transactions/", headers=exec_).status_code == 403


def test_admin_creates_user_and_weak_password_rejected(client):
    admin = auth(client, "admin")
    bad = client.post(f"{V1}/users/", headers=admin, json={"email": "n@x.com", "full_name": "N", "password": "alllowercase1", "role": "Auditor"})
    assert bad.status_code == 422
    ok = client.post(f"{V1}/users/", headers=admin, json={"email": "N@x.com", "full_name": "N", "password": "Str0ngPassw0rd", "role": "Auditor"})
    assert ok.status_code == 201 and ok.json()["email"] == "n@x.com"
    assert client.post(f"{V1}/users/", headers=admin, json={"email": "n@x.com", "full_name": "N", "password": "Str0ngPassw0rd", "role": "Auditor"}).status_code == 409
    me = client.get(f"{V1}/users/", headers=admin).json()
    admin_id = next(u["id"] for u in me if u["email"] == "admin@test.com")
    assert client.patch(f"{V1}/users/{admin_id}", headers=admin, json={"is_active": False}).status_code == 400
