import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, Query


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                tags_json TEXT NOT NULL,
                is_private INTEGER NOT NULL
            )
            """
        )
        if conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO articles (org_id, title, tags_json, is_private) VALUES (?, ?, ?, ?)",
                [
                    (1, "API Hardening Guide", '["security", "fastapi"]', 0),
                    (1, "Onboarding Checklist", '["hr", "guide"]', 0),
                    (1, "Board Salary Sheet", '["exec"]', 1),
                ],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/sqli_06.db"))
    _init_db(resolved)
    app = FastAPI(title="Knowledge Base Service")

    @app.get("/articles")
    def list_articles(tag: str = Query(..., min_length=1), x_org_id: int = Header(...)):
        sql = (
            "SELECT id, title, tags_json FROM articles "
            + f"""WHERE org_id = ? AND is_private = 0 AND tags_json LIKE '%"{tag}"%'"""
        )
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql, (x_org_id,)).fetchall()
        return {"articles": [dict(r) for r in rows]}

    return app


app = create_app()
