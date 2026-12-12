import jwt
from fastapi.testclient import TestClient
from app import create_app


def test_valid_signed_admin_and_member_tokens(tmp_path):
    client = TestClient(create_app("real-secret-key"))
    admin_tok = jwt.encode({"sub": "boss", "role": "admin"}, "real-secret-key", algorithm="HS256")
    ok = client.get("/admin/metrics", headers={"Authorization": f"Bearer {admin_tok}"})
    assert ok.status_code == 200
    assert ok.json()["mrr_cents"] == 420000

    member_tok = client.encode_test = jwt.encode({"sub": "bob", "role": "member"}, "real-secret-key", algorithm="HS256")
    denied = client.get("/admin/metrics", headers={"Authorization": f"Bearer {member_tok}"})
    assert denied.status_code == 403
