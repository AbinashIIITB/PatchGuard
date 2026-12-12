import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query


def _init_logs(root: Path) -> Path:
    log_dir = root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "2026-12-01.log").write_text("INFO startup ok", encoding="utf-8")
    (root / "config.log").write_text("JWT_SECRET=top_secret_signing_key", encoding="utf-8")
    return log_dir


def create_app(storage_root: str | Path | None = None) -> FastAPI:
    root = Path(storage_root or os.environ.get("PATCHGUARD_STORAGE_DIR", "/tmp/path_06_store"))
    log_dir = _init_logs(root)
    app = FastAPI(title="Log Viewer")

    @app.get("/logs/read")
    def read_log(day: str = Query(..., min_length=1)):
        target = log_dir / f"{day}.log"
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Log not found")
        return {"day": day, "text": target.read_text(encoding="utf-8")}

    return app


app = create_app()
