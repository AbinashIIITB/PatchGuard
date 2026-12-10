import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header
from pydantic import BaseModel


class ArchiveRequest(BaseModel):
    ids: list[str]


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                archived INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        if conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO tasks (id, org_id, title, archived) VALUES (?, ?, ?, 0)",
                [
                    (1, 1, "Rotate keys"),
                    (2, 1, "Patch gateway"),
                    (3, 1, "Review logs"),
                    (4, 2, "Org2 critical task"),
                ],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/sqli_07.db"))
    _init_db(resolved)
    app = FastAPI(title="Task Archive Service")

    @app.post("/tasks/archive")
    def archive_tasks(payload: ArchiveRequest, x_org_id: int = Header(...)):
        joined = ",".join(payload.ids)
        sql = f"UPDATE tasks SET archived = 1 WHERE org_id = {x_org_id} AND id IN ({joined})"
        with sqlite3.connect(resolved) as conn:
            cur = conn.execute(sql)
            conn.commit()
        return {"archived_count": cur.rowcount}

    @app.get("/tasks")
    def list_tasks(x_org_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, org_id, title, archived FROM tasks WHERE org_id = ? ORDER BY id",
                (x_org_id,),
            ).fetchall()
        return {"tasks": [dict(r) for r in rows]}

    return app


app = create_app()
