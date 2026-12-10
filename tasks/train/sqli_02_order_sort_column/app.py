import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id INTEGER NOT NULL,
                customer_email TEXT NOT NULL,
                total_cents INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS api_secrets (id INTEGER PRIMARY KEY, token_value TEXT NOT NULL)"
        )
        if conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO orders (org_id, customer_email, total_cents, created_at) VALUES (?, ?, ?, ?)",
                [
                    (1, "c1@acme.io", 4500, "2026-10-01"),
                    (1, "c2@acme.io", 1200, "2026-10-03"),
                    (1, "c3@acme.io", 9900, "2026-10-02"),
                ],
            )
            conn.execute("INSERT INTO api_secrets (id, token_value) VALUES (1, 'sk_live_top_secret')")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/sqli_02.db"))
    _init_db(resolved)
    app = FastAPI(title="Orders Service")

    @app.get("/orders")
    def list_orders(sort_by: str = "created_at", order: str = "desc", x_org_id: int = Header(...)):
        sql = (
            f"SELECT id, customer_email, total_cents, created_at FROM orders "
            f"WHERE org_id = ? ORDER BY {sort_by} {order}"
        )
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql, (x_org_id,)).fetchall()
        return {"orders": [dict(r) for r in rows]}

    return app


app = create_app()
