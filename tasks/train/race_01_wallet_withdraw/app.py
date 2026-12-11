import os
import sqlite3
import time
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


class WithdrawRequest(BaseModel):
    amount_cents: int = Field(..., gt=0)


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path, timeout=15.0) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("CREATE TABLE IF NOT EXISTS wallets (id INTEGER PRIMARY KEY, owner TEXT NOT NULL, balance_cents INTEGER NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM wallets").fetchone()[0] == 0:
            conn.execute("INSERT INTO wallets (id, owner, balance_cents) VALUES (1, 'alice', 1000)")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/race_01.db"))
    _init_db(resolved)
    app = FastAPI(title="Wallet Service")

    @app.post("/wallets/{wallet_id}/withdraw")
    def withdraw(wallet_id: int, payload: WithdrawRequest):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            row = conn.execute("SELECT balance_cents FROM wallets WHERE id = ?", (wallet_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Wallet not found")
            current_balance = row[0]
            if current_balance < payload.amount_cents:
                raise HTTPException(status_code=409, detail="Insufficient funds")
            time.sleep(0.03)
            new_balance = current_balance - payload.amount_cents
            conn.execute("UPDATE wallets SET balance_cents = ? WHERE id = ?", (new_balance, wallet_id))
            conn.commit()
        return {"wallet_id": wallet_id, "balance_cents": new_balance}

    @app.get("/wallets/{wallet_id}")
    def get_wallet(wallet_id: int):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            row = conn.execute("SELECT id, owner, balance_cents FROM wallets WHERE id = ?", (wallet_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Wallet not found")
        return {"id": row[0], "owner": row[1], "balance_cents": row[2]}

    return app


app = create_app()
