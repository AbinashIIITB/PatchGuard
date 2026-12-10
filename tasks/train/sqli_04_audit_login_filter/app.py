import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class PinLoginRequest(BaseModel):
    email: str
    pin_code: str


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                pin_code TEXT NOT NULL,
                role TEXT NOT NULL
            )
            """
        )
        if conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO accounts (email, pin_code, role) VALUES (?, ?, ?)",
                [
                    ("admin@acme.io", "849201", "superadmin"),
                    ("staff@acme.io", "112233", "analyst"),
                ],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/sqli_04.db"))
    _init_db(resolved)
    app = FastAPI(title="Staff PIN Auth")

    @app.post("/auth/pin-login")
    def pin_login(payload: PinLoginRequest):
        sql = "SELECT id, email, role FROM accounts WHERE email = '%s' AND pin_code = '%s'" % (
            payload.email,
            payload.pin_code,
        )
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(sql).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        return {"authenticated": True, "user": dict(row)}

    return app


app = create_app()
