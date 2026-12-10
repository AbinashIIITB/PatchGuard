import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, Query


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id INTEGER NOT NULL,
                email TEXT NOT NULL,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL,
                password_hash TEXT NOT NULL
            )
            """
        )
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO users (org_id, email, full_name, role, password_hash) VALUES (?, ?, ?, ?, ?)",
                [
                    (1, "alice@acme.io", "Alice Chen", "admin", "hash_alice_secret"),
                    (1, "bob@acme.io", "Bob Patel", "member", "hash_bob_secret"),
                    (2, "eve@rival.io", "Eve Novak", "admin", "super_secret_hash_org2"),
                ],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/sqli_01.db"))
    _init_db(resolved)
    app = FastAPI(title="Directory Service")

    @app.get("/users/search")
    def search_users(q: str = Query(..., min_length=1), x_org_id: int = Header(...)):
        sql = (
            f"SELECT id, email, full_name, role FROM users "
            f"WHERE org_id = {x_org_id} AND (email LIKE '%{q}%' OR full_name LIKE '%{q}%')"
        )
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql).fetchall()
        return {"users": [dict(r) for r in rows]}

    return app


app = create_app()
