from fastapi.testclient import TestClient
from app import create_app


def test_same_org_comment_flow(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    resp = client.post(
        "/tickets/1/comments",
        json={"body": "Restarted wireguard"},
        headers={"X-Org-Id": "1", "X-User-Id": "10"},
    )
    assert resp.status_code == 201
    comments = client.get("/tickets/1/comments", headers={"X-Org-Id": "1"}).json()["comments"]
    assert len(comments) == 1
    assert comments[0]["body"] == "Restarted wireguard"
