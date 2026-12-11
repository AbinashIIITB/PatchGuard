import os
import sqlite3
from pathlib import Path
from typing import Any
from fastapi import FastAPI, Header


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS invites (id INTEGER PRIMARY KEY AUTOINCREMENT, org_id INTEGER NOT NULL, email TEXT NOT NULL, role TEXT NOT NULL, is_billing_owner INTEGER NOT NULL)")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/mass_06.db"))
    _init_db(resolved)
    app = FastAPI(title="Team Invites")

    @app.post("/invites", status_code=201)
    def create_invite(payload: dict[str, Any], x_org_id: int = Header(...)):
        record = {"org_id": x_org_id, "role": "viewer", "is_billing_owner": 0}
        record.update(payload)
        with sqlite3.connect(resolved) as conn:
            cur = conn.execute(
                "INSERT INTO invites (org_id, email, role, is_billing_owner) VALUES (?, ?, ?, ?)",
                (record["org_id"], record["email"], record["role"], int(bool(record["is_billing_owner"]))),
            )
            conn.commit()
        return {"id": cur.lastrowid, **record}

    return app


app = create_app()
