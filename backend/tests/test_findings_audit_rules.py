from sqlalchemy import text

from app.models import AuditLog, Finding
from tests.conftest import auth, csv_upload

V1 = "/api/v1"


def _tx(client, ref="T1", emp="EMP-001"):
    h = auth(client, "officer")
    csv_upload(client, h, f"tx_ref,tx_date,amount,category,employee_code\n{ref},2026-12-01,100,Meals,{emp}")
    return client.get(f"{V1}/transactions/", headers=h).json()[0]["id"]


def _finding(client, tx_id, **kw):
    body = {"transaction_id": tx_id, "severity": "High", "category": "policy_violation", "explanation": "x", **kw}
    return client.post(f"{V1}/findings/", headers=auth(client, "officer"), json=body)


def test_finding_needs_target_and_valid_enums(client):
    h = auth(client, "officer")
    assert client.post(f"{V1}/findings/", headers=h, json={"severity": "High", "category": "duplicate", "explanation": "x"}).status_code == 422
    assert _finding(client, _tx(client), severity="Huge").status_code == 422


def test_llm_cap_and_citation_support(client, db):
    from app.schemas.finding import CitationItem, FindingCreate
    from app.services.finding_service import create_finding
    tx_id = _tx(client)
    p = FindingCreate(transaction_id=tx_id, severity="Critical", category="policy_violation", explanation="x")
    f = create_finding(db, p, None, source="llm")
    assert f.severity == "Medium" and f.is_supported is False
    p2 = p.model_copy(update={"citations": [CitationItem(doc_id="POL-1", clause="4.2", excerpt="...")]})
    f2 = create_finding(db, p2, None, source="llm")
    assert f2.severity == "Critical" and f2.is_supported is True


def test_status_workflow_and_feedback(client, db):
    fid = _finding(client, _tx(client)).json()["id"]
    h = auth(client, "officer")
    url = f"{V1}/findings/{fid}"
    assert client.patch(url, headers=h, json={"status": "Confirmed"}).status_code == 409  # New -> Confirmed illegal
    assert client.patch(url, headers=h, json={"status": "In Review"}).status_code == 200
    assert client.patch(url, headers=h, json={"status": "Dismissed"}).status_code == 422  # needs comment
    ok = client.patch(url, headers=h, json={"status": "Dismissed", "comment": "Approved by CFO"})
    assert ok.status_code == 200 and ok.json()["status"] == "Dismissed" and ok.json()["reviewed_by"]
    detail = client.get(url, headers=h).json()
    assert detail["comments"][0]["body"] == "Approved by CFO"
    from app.models import FeedbackLabel
    assert db.query(FeedbackLabel).one().label == "false_positive"


def test_finance_staff_scope_and_permissions(client):
    tx_id = _tx(client, emp="EMP-001")
    fid = _finding(client, tx_id).json()["id"]
    own, other, auditor = auth(client, "staff"), auth(client, "staff2"), auth(client, "auditor")
    assert [f["id"] for f in client.get(f"{V1}/findings/", headers=own).json()] == [fid]
    assert client.get(f"{V1}/findings/", headers=other).json() == []
    assert client.get(f"{V1}/findings/{fid}", headers=other).status_code == 404
    assert client.patch(f"{V1}/findings/{fid}", headers=own, json={"status": "In Review"}).status_code == 403
    assert client.patch(f"{V1}/findings/{fid}", headers=own, json={"justification": "CEO approved"}).json()["justification"] == "CEO approved"
    assert client.patch(f"{V1}/findings/{fid}", headers=auditor, json={"justification": "x"}).status_code == 403
    assert client.get(f"{V1}/findings/{fid}", headers=auditor).status_code == 200


def test_audit_chain_valid_then_tamper_detected(client, db):
    h = auth(client, "admin")
    _finding(client, _tx(client))
    ok = client.get(f"{V1}/audit-log/verify", headers=h).json()
    assert ok["valid"] is True and ok["entries_checked"] >= 3 and len(ok["head_hash"]) == 64
    db.execute(text("UPDATE audit_log SET details = '{\"tampered\": true}' WHERE id = 2"))  # SQLite has no trigger
    db.commit()
    bad = client.get(f"{V1}/audit-log/verify", headers=h).json()
    assert bad["valid"] is False and bad["broken_at_id"] == 2


def test_rule_scan_limit_duplicate_split_and_idempotent(client, db):
    h = auth(client, "officer")
    csv_upload(client, h, "\n".join([
        "tx_ref,tx_date,amount,category,vendor,employee_code",
        "R1,2026-12-01,120000,Travel,V One,EMP-001",       # over 50,000 limit (>2x -> High) + unapproved vendor
        "R2,2026-12-02,49500,Supplies,V Two,EMP-001",       # split pair, each under limit
        "R3,2026-12-02,49800,Supplies,V Two,EMP-001",
        "R4,2026-12-03,5000,Meals,V Three,EMP-002",         # duplicate pair
        "R5,2026-12-03,5000,Meals,V Three,EMP-002",
    ]))
    res = client.post(f"{V1}/scans/", headers=h, json={"date_from": "2026-12-01", "date_to": "2026-12-31"}).json()
    assert res["transactions_scanned"] == 5 and res["findings_created"] > 0
    codes = sorted({f.rule_code for f in db.query(Finding).all()})
    assert codes == ["FR-DET-01", "FR-DET-02", "FR-DET-04", "FR-DET-07"]
    assert db.query(Finding).filter(Finding.rule_code == "FR-DET-02").one().severity == "High"
    again = client.post(f"{V1}/scans/", headers=h, json={"date_from": "2026-12-01", "date_to": "2026-12-31"}).json()
    assert again["findings_created"] == 0
    summary = client.get(f"{V1}/dashboard/summary", headers=auth(client, "exec")).json()
    assert summary["transaction_amount_by_currency"]["BDT"] == "229300.00" and summary["total_findings"] == res["findings_created"]


def test_validators_and_ml():
    from app.ml.anomaly import benford_deviation, compute_z_scores
    from app.utils.validators import is_valid_bd_bin, is_valid_bd_tin, parse_amount
    assert is_valid_bd_bin("123456789") and is_valid_bd_bin("1234567890123")
    assert not is_valid_bd_bin("123456789012345") and not is_valid_bd_bin("12345678901")  # old regex accepted junk
    assert is_valid_bd_tin("1234 5678 9012") and not is_valid_bd_tin("123")
    assert str(parse_amount("1,234.567")) == "1234.57"
    for bad in ("NaN", "Infinity", "abc", "-1", "0", ""):
        try:
            parse_amount(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    assert compute_z_scores([1, 1, 1]) == [0.0, 0.0, 0.0] and benford_deviation([100, 200, 150]) >= 0
