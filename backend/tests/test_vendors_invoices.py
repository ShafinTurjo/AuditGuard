from app.models import Vendor
from tests.conftest import auth

V1 = "/api/v1"
PDF = b"%PDF-1.4\n% not a real pdf body\n"


def _vendor(client, h, **kw):
    body = {"name": "Acme Ltd", "tax_id": "1234-567-890-12", "vat_reg_no": "123456789", "bank_account": "0011223344556677", **kw}
    return client.post(f"{V1}/vendors/", headers=h, json=body)


def test_vendor_validation_masking_and_encryption(client, db):
    h = auth(client, "officer")
    assert _vendor(client, h, tax_id="12").status_code == 422
    assert _vendor(client, h, vat_reg_no="1234").status_code == 422
    res = _vendor(client, h)
    assert res.status_code == 201
    out = res.json()
    assert out["bank_account_masked"].endswith("6677") and "0011" not in out["bank_account_masked"]
    assert out["tax_id_masked"].endswith("9012") and out["is_approved"] is False
    from sqlalchemy import text
    raw = db.execute(text("SELECT bank_account, tax_id FROM vendors")).one()
    assert "0011223344556677" not in raw[0] and "123456789012" not in raw[1]  # ciphertext at rest
    assert _vendor(client, h, name="Other", vat_reg_no=None).status_code == 409  # same TIN
    assert _vendor(client, h, name="  acme   LTD ", tax_id=None).status_code == 409  # same normalised name


def test_finance_staff_cannot_self_approve_vendor(client):
    assert _vendor(client, auth(client, "staff"), is_approved=True).status_code == 403


def test_fuzzy_match(client):
    h = auth(client, "officer")
    _vendor(client, h, name="Dhaka Office Supplies Ltd", tax_id=None)
    m = client.get(f"{V1}/vendors/match", headers=h, params={"name": "Dhaka Office Suplies Ltd"}).json()
    assert m and m[0]["name"] == "Dhaka Office Supplies Ltd"


def _inv(vendor_id, **kw):
    return {"invoice_number": "INV-1", "vendor_id": vendor_id, "invoice_date": "2026-12-01", "subtotal": "1000.00",
            "vat_amount": "150.00", "total_amount": "1150.00", **kw}


def test_invoice_create_and_validation(client):
    h = auth(client, "staff")
    vid = _vendor(client, auth(client, "officer")).json()["id"]
    assert client.post(f"{V1}/invoices/", headers=h, json=_inv(999)).status_code == 404
    assert client.post(f"{V1}/invoices/", headers=h, json=_inv(vid, total_amount="-1")).status_code == 422
    assert client.post(f"{V1}/invoices/", headers=h, json=_inv(vid)).status_code == 201


def test_invoice_upload_flow(client):
    h = auth(client, "staff")
    vid = _vendor(client, auth(client, "officer")).json()["id"]
    form = {"vendor_id": str(vid), "invoice_number": "INV-77", "invoice_date": "2026-12-02", "total_amount": "1,150.00", "vat_amount": "150.00"}
    # unreadable file + missing fields -> 422 with extracted draft (human correction path)
    r = client.post(f"{V1}/ingest/invoices", headers=h, data={"vendor_id": str(vid)}, files={"file": ("a.pdf", PDF)})
    assert r.status_code == 422 and "extracted" in r.json()["detail"]
    ok = client.post(f"{V1}/ingest/invoices", headers=h, data=form, files={"file": ("a.pdf", PDF)})
    assert ok.status_code == 201, ok.text
    assert ok.json()["subtotal"] == "1000.00" and ok.json()["file_hash"]
    assert client.post(f"{V1}/ingest/invoices", headers=h, data=form, files={"file": ("b.pdf", PDF)}).status_code == 409
    assert client.post(f"{V1}/ingest/invoices", headers=h, data=form, files={"file": ("evil.pdf", b"MZ\x90 executable")}).status_code == 400


def test_ocr_regex_parser():
    from app.services.ocr_service import parse_invoice_fields
    text = "Invoice No: INV-2026/045\nDate: 2026-12-03\nSubtotal: 1,000.00\nVAT (15%): 150.00\nGrand Total: 1,150.00"
    f = parse_invoice_fields(text)
    assert f == {"invoice_number": "INV-2026/045", "invoice_date": "2026-12-03", "subtotal": "1,000.00",
                 "vat_amount": "150.00", "total_amount": "1,150.00"}
