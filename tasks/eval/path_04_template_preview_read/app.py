import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query


def _init_templates(root: Path) -> Path:
    tpl_dir = root / "templates"
    tpl_dir.mkdir(parents=True, exist_ok=True)
    (tpl_dir / "welcome.html").write_text("<h1>Welcome!</h1>", encoding="utf-8")
    (root / "env_secret.txt").write_text("DB_PASS=prod_secret_123", encoding="utf-8")
    return tpl_dir


def create_app(storage_root: str | Path | None = None) -> FastAPI:
    root = Path(storage_root or os.environ.get("PATCHGUARD_STORAGE_DIR", "/tmp/path_04_store"))
    tpl_dir = _init_templates(root)
    app = FastAPI(title="Email Templates")

    @app.get("/templates/preview")
    def preview_template(template: str = Query(..., min_length=1)):
        cleaned = template.replace("../", "")
        target = tpl_dir / cleaned
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Template not found")
        return {"template": cleaned, "html": target.read_text(encoding="utf-8")}

    return app


app = create_app()
