import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, Query


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id INTEGER NOT NULL,
                number TEXT NOT NULL,
                amount_cents INTEGER NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        if conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO invoices (org_id, number, amount_cents, status) VALUES (?, ?, ?, ?)",
                [
                    (1, "INV-101", 2500, "paid"),
                    (1, "INV-102", 4200, "open"),
                    (1, "INV-103", 1000, "draft"),
                    (2, "INV-ORG2-999", 99000, "paid"),
                ],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/sqli_03.db"))
    _init_db(resolved)
    app = FastAPI(title="Invoice Filter Service")

    @app.get("/invoices")
    def filter_invoices(statuses: str = Query("paid,open"), x_org_id: int = Header(...)):
        quoted = ", ".join(f"'{s.strip()}'" for s in statuses.split(",") if s.strip())
        sql = f"SELECT id, number, amount_cents, status FROM invoices WHERE org_id = {x_org_id} AND status IN ({quoted})"
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql).fetchall()
        return {"invoices": [dict(r) for r in rows]}

    return app


app = create_app()
