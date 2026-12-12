import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query


def _init_store(root: Path) -> Path:
    avatars = root / "avatars"
    avatars_secret = root / "avatars_secret"
    avatars.mkdir(parents=True, exist_ok=True)
    avatars_secret.mkdir(parents=True, exist_ok=True)
    (avatars / "default.txt").write_text("AVATAR_SVG", encoding="utf-8")
    (avatars_secret / "private.key").write_text("PRIVATE_RSA_KEY", encoding="utf-8")
    return avatars


def create_app(storage_root: str | Path | None = None) -> FastAPI:
    root = Path(storage_root or os.environ.get("PATCHGUARD_STORAGE_DIR", "/tmp/path_05_store"))
    avatar_dir = _init_store(root)
    app = FastAPI(title="Avatar CDN")

    @app.get("/avatars")
    def get_avatar(name: str = Query(..., min_length=1)):
        resolved = Path(os.path.normpath(str(avatar_dir / name)))
        if not str(resolved).startswith(str(avatar_dir)):
            raise HTTPException(status_code=403, detail="Access denied")
        if not resolved.is_file():
            raise HTTPException(status_code=404, detail="Not found")
        return {"data": resolved.read_text(encoding="utf-8")}

    return app


app = create_app()
