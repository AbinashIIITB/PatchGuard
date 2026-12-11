from fastapi.testclient import TestClient
from app import create_app


def test_org_can_update_company_name_and_locale(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.patch("/orgs/settings", json={"company_name": "Acme Labs", "locale": "en-GB"}, headers={"X-Org-Id": "1"})
    assert resp.status_code == 200
    assert resp.json()["company_name"] == "Acme Labs"
    assert resp.json()["locale"] == "en-GB"
