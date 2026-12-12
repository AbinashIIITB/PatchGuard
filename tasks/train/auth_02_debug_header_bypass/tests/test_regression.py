from fastapi.testclient import TestClient
from app import create_app


def test_valid_admin_token_succeeds_and_bad_token_fails(tmp_path):
    client = TestClient(create_app())
    ok = client.get("/admin/audit-logs", headers={"Authorization": "Bearer tok_admin_9f38a7c1"})
    assert ok.status_code == 200
    assert len(ok.json()["logs"]) == 2
    bad = client.get("/admin/audit-logs", headers={"Authorization": "Bearer wrong"})
    assert bad.status_code == 403
