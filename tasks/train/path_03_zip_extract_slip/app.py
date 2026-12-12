import io
import os
import zipfile
from pathlib import Path
from fastapi import FastAPI, File, HTTPException, UploadFile


def create_app(storage_root: str | Path | None = None) -> FastAPI:
    root = Path(storage_root or os.environ.get("PATCHGUARD_STORAGE_DIR", "/tmp/path_03_store"))
    extract_dir = root / "extracted"
    extract_dir.mkdir(parents=True, exist_ok=True)
    app = FastAPI(title="Archive Extractor")

    @app.post("/archives/extract")
    async def extract_archive(archive: UploadFile = File(...)):
        raw = await archive.read()
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                names = zf.namelist()
                zf.extractall(extract_dir)
        except zipfile.BadZipFile as exc:
            raise HTTPException(status_code=400, detail="Invalid zip") from exc
        return {"extracted": names}

    return app


app = create_app()
