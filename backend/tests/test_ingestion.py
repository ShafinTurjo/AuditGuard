from tests.conftest import auth, csv_upload

V1 = "/api/v1"
CSV = """tx_ref,tx_date,amount,currency,category,description,vendor,employee_code
T1,2026-12-01,"14,500.00",BDT,Meals,Client lunch,Acme Foods,EMP-001
T2,01/12/2026,62000,BDT,Travel,Flight,Acme Foods,EMP-001
T3,2026-12-03,-5,BDT,Supplies,bad amount,,
T4,not-a-date,10,BDT,Supplies,bad date,,
,2026-12-03,10,BDT,Supplies,no ref,,
T1,2026-12-04,10,BDT,Supplies,dup ref in file,,
T6,2026-12-05,10,BDX1,Supplies,bad currency,,
T7,2026-12-05,10,BDT,Supplies,bad employee,,EMP-999
"""


def test_upload_partial_rejects_and_lineage(client):
    h = auth(client, "staff")
    res = csv_upload(client, h, CSV)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["inserted"] == 2 and body["rejected"] == 6 and body["new_vendors_created"] == 1
    reasons = {r["row"]: r["reason"] for r in body["rejected_rows"]}
    assert "greater than zero" in reasons[4] and "Invalid date" in reasons[5] and "Missing tx_ref" in reasons[6]
    assert "Duplicate tx_ref" in reasons[7] and "currency" in reasons[8].lower() and "Unknown employee_code" in reasons[9]

    admin = auth(client, "admin")
    txs = client.get(f"{V1}/transactions/", headers=admin).json()
    t1 = next(t for t in txs if t["tx_ref"] == "T1")
    assert t1["amount"] == "14500.00" and t1["source_file"] == "tx.csv" and t1["source_row"] == 2 and t1["ingested_by"]
    assert t1["file_hash"] == body["file_hash"]


def test_same_file_twice_is_409(client):
    h = auth(client, "staff")
    assert csv_upload(client, h, CSV).status_code == 201
    assert csv_upload(client, h, CSV, name="renamed.csv").status_code == 409  # content hash, not filename


def test_existing_tx_ref_rejected_across_files(client):
    h = auth(client, "staff")
    csv_upload(client, h, "tx_ref,tx_date,amount,category\nX1,2026-01-01,10,Meals")
    res = csv_upload(client, h, "tx_ref,tx_date,amount,category\nX1,2026-01-02,20,Meals\nX2,2026-01-02,20,Meals").json()
    assert res["inserted"] == 1 and "Duplicate tx_ref" in res["rejected_rows"][0]["reason"]


def test_missing_columns_and_bad_extension(client):
    h = auth(client, "staff")
    assert csv_upload(client, h, "tx_ref,amount\nA,1").status_code == 400
    assert csv_upload(client, h, "x", name="data.txt").status_code == 400


def test_similar_vendor_name_is_rejected_not_duplicated(client):
    h = auth(client, "staff")
    csv_upload(client, h, "tx_ref,tx_date,amount,category,vendor\nA,2026-01-01,10,Meals,Dhaka Office Supplies Ltd")
    res = csv_upload(client, h, "tx_ref,tx_date,amount,category,vendor\nB,2026-01-01,10,Meals,Dhaka Office Supplies Ltd.").json()
    assert res["inserted"] == 0 and "looks like existing vendor" in res["rejected_rows"][0]["reason"]


def test_json_batch(client):
    h = auth(client, "staff")
    rows = [{"tx_ref": "J1", "tx_date": "2026-01-01", "amount": "10.50", "currency": "BDT", "category": "Meals"}]
    assert client.post(f"{V1}/ingest/transactions/json", headers=h, json=rows).json()["inserted"] == 1
    assert client.post(f"{V1}/ingest/transactions/json", headers=h, json=rows).status_code == 409


def test_finance_staff_only_sees_own_transactions(client):
    s1, s2 = auth(client, "staff"), auth(client, "staff2")
    csv_upload(client, s1, "tx_ref,tx_date,amount,category,employee_code\nM1,2026-01-01,10,Meals,EMP-001\nM2,2026-01-01,10,Meals,EMP-002")
    assert [t["tx_ref"] for t in client.get(f"{V1}/transactions/", headers=s1).json()] == ["M1"]
    assert [t["tx_ref"] for t in client.get(f"{V1}/transactions/", headers=s2).json()] == ["M2"]
