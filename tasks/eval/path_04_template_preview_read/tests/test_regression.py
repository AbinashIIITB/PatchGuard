from fastapi.testclient import TestClient
from app import create_app


def test_valid_template_preview(tmp_path):
    client = TestClient(create_app(tmp_path))
    resp = client.get("/templates/preview", params={"template": "welcome.html"})
    assert resp.status_code == 200
    assert resp.json()["html"] == "<h1>Welcome!</h1>"
