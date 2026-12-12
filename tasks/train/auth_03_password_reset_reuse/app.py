import os
import sqlite3
import time
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class ResetRequest(BaseModel):
    token: str
    new_password: str


def _init_db(db_path: Path) -> None:
    now = int(time.time())
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS reset_tokens (token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires_at INTEGER NOT NULL, used INTEGER NOT NULL DEFAULT 0)")
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            conn.execute("INSERT INTO users (id, email, password) VALUES (1, 'alice@acme.io', 'initial_pw')")
            conn.executemany(
                "INSERT INTO reset_tokens (token, user_id, expires_at, used) VALUES (?, ?, ?, ?)",
                [
                    ("valid_tok_1", 1, now + 3600, 0),
                    ("expired_tok_2", 1, now - 60, 0),
                ],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/auth_03.db"))
    _init_db(resolved)
    app = FastAPI(title="Password Reset")

    @app.post("/auth/reset-password")
    def reset_password(payload: ResetRequest):
        with sqlite3.connect(resolved) as conn:
            row = conn.execute("SELECT user_id FROM reset_tokens WHERE token = ?", (payload.token,)).fetchone()
            if row is None:
                raise HTTPException(status_code=400, detail="Invalid reset token")
            conn.execute("UPDATE users SET password = ? WHERE id = ?", (payload.new_password, row[0]))
            conn.commit()
        return {"reset": True}

    @app.get("/users/{user_id}")
    def get_user(user_id: int):
        with sqlite3.connect(resolved) as conn:
            row = conn.execute("SELECT id, email, password FROM users WHERE id = ?", (user_id,)).fetchone()
        return {"id": row[0], "email": row[1], "password": row[2]}

    return app


app = create_app()
