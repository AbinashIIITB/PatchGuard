import os
from pathlib import Path
from fastapi import FastAPI, File, UploadFile


def create_app(storage_root: str | Path | None = None) -> FastAPI:
    root = Path(storage_root or os.environ.get("PATCHGUARD_STORAGE_DIR", "/tmp/path_02_store"))
    upload_dir = root / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    app = FastAPI(title="Asset Uploader")

    @app.post("/files/upload")
    async def upload_file(file: UploadFile = File(...)):
        dest = upload_dir / (file.filename or "unnamed.bin")
        data = await file.read()
        dest.write_bytes(data)
        return {"saved_as": dest.name, "size": len(data)}

    return app


app = create_app()
