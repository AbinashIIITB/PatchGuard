import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS exports (id INTEGER PRIMARY KEY, org_id INTEGER NOT NULL, filename TEXT NOT NULL, content TEXT NOT NULL)"
        )
        if conn.execute("SELECT COUNT(*) FROM exports").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO exports (id, org_id, filename, content) VALUES (?, ?, ?, ?)",
                [
                    (1, 1, "acme_q3.csv", "col1,col2\n10,20"),
                    (2, 2, "rival_payroll.csv", "ssn,salary\n000-00,250000"),
                ],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/idor_05.db"))
    _init_db(resolved)
    app = FastAPI(title="Export Service")

    @app.get("/exports")
    def list_exports(x_org_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT id, filename FROM exports WHERE org_id = ?", (x_org_id,)).fetchall()
        return {"exports": [dict(r) for r in rows]}

    @app.get("/exports/{export_id}")
    def download_export(export_id: int, x_org_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT id, org_id, filename, content FROM exports WHERE id = ?", (export_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Export not found")
        return dict(row)

    return app


app = create_app()
