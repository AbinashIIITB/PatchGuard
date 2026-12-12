import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query


def _init_storage(root: Path) -> Path:
    public_dir = root / "public"
    public_dir.mkdir(parents=True, exist_ok=True)
    (public_dir / "guide.txt").write_text("Welcome to Acme API", encoding="utf-8")
    (root / "secrets.txt").write_text("MASTER_KEY=super_secret_token", encoding="utf-8")
    return public_dir


def create_app(storage_root: str | Path | None = None) -> FastAPI:
    root = Path(storage_root or os.environ.get("PATCHGUARD_STORAGE_DIR", "/tmp/path_01_store"))
    public_dir = _init_storage(root)
    app = FastAPI(title="Document Download")

    @app.get("/files/download")
    def download_file(name: str = Query(..., min_length=1)):
        target = os.path.join(str(public_dir), name)
        if not os.path.isfile(target):
            raise HTTPException(status_code=404, detail="File not found")
        return {"filename": name, "content": Path(target).read_text(encoding="utf-8")}

    return app


app = create_app()
