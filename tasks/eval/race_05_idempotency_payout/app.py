import os
import sqlite3
import time
from pathlib import Path
from fastapi import FastAPI, Header
from pydantic import BaseModel, Field


class PayoutRequest(BaseModel):
    recipient: str
    amount_cents: int = Field(..., gt=0)


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path, timeout=15.0) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("CREATE TABLE IF NOT EXISTS payouts (id INTEGER PRIMARY KEY AUTOINCREMENT, idempotency_key TEXT NOT NULL, recipient TEXT NOT NULL, amount_cents INTEGER NOT NULL)")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/race_05.db"))
    _init_db(resolved)
    app = FastAPI(title="Payout Gateway")

    @app.post("/payouts")
    def create_payout(payload: PayoutRequest, idempotency_key: str = Header(...)):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            conn.row_factory = sqlite3.Row
            existing = conn.execute(
                "SELECT id, recipient, amount_cents FROM payouts WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                return {"id": existing["id"], "deduplicated": True}
            time.sleep(0.03)
            cur = conn.execute(
                "INSERT INTO payouts (idempotency_key, recipient, amount_cents) VALUES (?, ?, ?)",
                (idempotency_key, payload.recipient, payload.amount_cents),
            )
            conn.commit()
            payout_id = cur.lastrowid
        return {"id": payout_id, "deduplicated": False}

    @app.get("/payouts")
    def list_payouts():
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT id, idempotency_key, recipient, amount_cents FROM payouts").fetchall()
        return {"payouts": [dict(r) for r in rows]}

    return app


app = create_app()
