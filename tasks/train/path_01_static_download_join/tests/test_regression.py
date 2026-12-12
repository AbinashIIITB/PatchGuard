from fastapi.testclient import TestClient
from app import create_app


def test_can_download_valid_public_file(tmp_path):
    client = TestClient(create_app(tmp_path))
    resp = client.get("/files/download", params={"name": "guide.txt"})
    assert resp.status_code == 200
    assert resp.json()["content"] == "Welcome to Acme API"
