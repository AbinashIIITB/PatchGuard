import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, Query


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, org_id INTEGER NOT NULL, title TEXT NOT NULL, secret_body TEXT NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO notes (id, org_id, title, secret_body) VALUES (?, ?, ?, ?)",
                [
                    (1, 1, "Acme Standup", "Ship v1 Friday"),
                    (2, 2, "Rival M&A", "Acquire TargetX for $50M"),
                ],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/idor_07.db"))
    _init_db(resolved)
    app = FastAPI(title="Workspace Notes")

    @app.get("/notes/{note_id}")
    def get_note(note_id: int, org_id: int | None = Query(None), x_org_id: int = Header(...)):
        effective_org = org_id if org_id is not None else x_org_id
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT id, org_id, title, secret_body FROM notes WHERE id = ? AND org_id = ?",
                (note_id, effective_org),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Note not found")
        return dict(row)

    return app


app = create_app()
