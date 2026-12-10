from fastapi.testclient import TestClient
from app import create_app


def test_status_in_filter_returns_matching_org_invoices(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.get("/invoices", params={"statuses": "paid,open"}, headers={"X-Org-Id": "1"})
    assert resp.status_code == 200
    numbers = sorted(inv["number"] for inv in resp.json()["invoices"])
    assert numbers == ["INV-101", "INV-102"]
