from fastapi.testclient import TestClient
from app import create_app


def test_normal_file_upload_saved_inside_uploads(tmp_path):
    client = TestClient(create_app(tmp_path))
    resp = client.post(
        "/files/upload",
        files={"file": ("avatar.png", b"PNGDATA", "image/png")},
    )
    assert resp.status_code == 200
    assert (tmp_path / "uploads" / "avatar.png").read_bytes() == b"PNGDATA"
