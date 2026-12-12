import io
import zipfile
from fastapi.testclient import TestClient
from app import create_app


def test_valid_zip_extracts_cleanly(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("docs/readme.txt", "hello world")
    client = TestClient(create_app(tmp_path))
    resp = client.post(
        "/archives/extract",
        files={"archive": ("good.zip", buf.getvalue(), "application/zip")},
    )
    assert resp.status_code == 200
    assert (tmp_path / "extracted" / "docs" / "readme.txt").read_text() == "hello world"
