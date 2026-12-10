import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS api_keys (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, label TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0)"
        )
        if conn.execute("SELECT COUNT(*) FROM api_keys").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO api_keys (id, user_id, label, revoked) VALUES (?, ?, ?, 0)",
                [(10, 1, "user1-cli"), (20, 2, "user2-prod")],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/idor_03.db"))
    _init_db(resolved)
    app = FastAPI(title="API Key Manager")

    @app.delete("/api-keys/{key_id}")
    def revoke_key(key_id: int, x_user_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            cur = conn.execute("UPDATE api_keys SET revoked = 1 WHERE id = ? AND revoked = 0", (key_id,))
            conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="API key not found")
        return {"revoked": True, "key_id": key_id}

    @app.get("/api-keys")
    def list_keys(x_user_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, label, revoked FROM api_keys WHERE user_id = ? ORDER BY id",
                (x_user_id,),
            ).fetchall()
        return {"keys": [dict(r) for r in rows]}

    return app


app = create_app()
