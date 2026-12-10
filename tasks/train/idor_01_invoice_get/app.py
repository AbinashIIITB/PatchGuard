import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY,
                org_id INTEGER NOT NULL,
                customer TEXT NOT NULL,
                amount_cents INTEGER NOT NULL
            )
            """
        )
        if conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO invoices (id, org_id, customer, amount_cents) VALUES (?, ?, ?, ?)",
                [
                    (101, 1, "Acme Corp", 15000),
                    (202, 2, "Rival Secret Client", 88000),
                ],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/idor_01.db"))
    _init_db(resolved)
    app = FastAPI(title="Billing Invoices")

    @app.get("/invoices/{invoice_id}")
    def get_invoice(invoice_id: int, x_org_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT id, org_id, customer, amount_cents FROM invoices WHERE id = ?",
                (invoice_id,),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Invoice not found")
        return dict(row)

    return app


app = create_app()
