import os
import sqlite3
from pathlib import Path
from typing import Any
from fastapi import FastAPI, Header


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT NOT NULL, display_name TEXT NOT NULL, bio TEXT NOT NULL, role TEXT NOT NULL, is_verified INTEGER NOT NULL)"
        )
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO users (id, email, display_name, bio, role, is_verified) VALUES (1, 'bob@acme.io', 'Bob', 'Engineer', 'member', 0)"
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/mass_01.db"))
    _init_db(resolved)
    app = FastAPI(title="User Profile Service")

    @app.patch("/users/me")
    def update_profile(payload: dict[str, Any], x_user_id: int = Header(...)):
        if not payload:
            return {"updated": False}
        assignments = ", ".join(f"{k} = ?" for k in payload.keys())
        values = [*payload.values(), x_user_id]
        with sqlite3.connect(resolved) as conn:
            conn.execute(f"UPDATE users SET {assignments} WHERE id = ?", values)
            conn.commit()
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT id, email, display_name, bio, role, is_verified FROM users WHERE id = ?", (x_user_id,)).fetchone()
        return dict(row)

    @app.get("/users/me")
    def get_profile(x_user_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT id, email, display_name, bio, role, is_verified FROM users WHERE id = ?", (x_user_id,)).fetchone()
        return dict(row)

    return app


app = create_app()
