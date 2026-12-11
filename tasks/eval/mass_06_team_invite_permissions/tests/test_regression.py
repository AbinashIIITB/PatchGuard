from fastapi.testclient import TestClient
from app import create_app


def test_create_standard_member_invite(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.post("/invites", json={"email": "dev@acme.io", "role": "member"}, headers={"X-Org-Id": "1"})
    assert resp.status_code == 201
    assert resp.json()["role"] == "member"
    assert bool(resp.json()["is_billing_owner"]) is False
