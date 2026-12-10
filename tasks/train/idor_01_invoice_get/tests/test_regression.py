from fastapi.testclient import TestClient
from app import create_app


def test_same_tenant_invoice_read_allowed(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.get("/invoices/101", headers={"X-Org-Id": "1"})
    assert resp.status_code == 200
    assert resp.json()["customer"] == "Acme Corp"
