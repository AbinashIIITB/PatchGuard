import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI
from pydantic import BaseModel


class UserRegister(BaseModel):
    email: str
    full_name: str
    role: str = "member"
    is_superuser: bool = False


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE NOT NULL, full_name TEXT NOT NULL, role TEXT NOT NULL, is_superuser INTEGER NOT NULL)"
        )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/mass_02.db"))
    _init_db(resolved)
    app = FastAPI(title="Registration Service")

    @app.post("/auth/register", status_code=201)
    def register(payload: UserRegister):
        with sqlite3.connect(resolved) as conn:
            cur = conn.execute(
                "INSERT INTO accounts (email, full_name, role, is_superuser) VALUES (?, ?, ?, ?)",
                (payload.email, payload.full_name, payload.role, int(payload.is_superuser)),
            )
            conn.commit()
            uid = cur.lastrowid
        return {"id": uid, "email": payload.email, "role": payload.role, "is_superuser": payload.is_superuser}

    return app


app = create_app()
