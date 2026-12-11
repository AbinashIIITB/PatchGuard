import os
import sqlite3
import time
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class RedeemRequest(BaseModel):
    code: str
    user_id: int


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path, timeout=15.0) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("CREATE TABLE IF NOT EXISTS coupons (code TEXT PRIMARY KEY, uses INTEGER NOT NULL, max_uses INTEGER NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS redemptions (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, user_id INTEGER NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM coupons").fetchone()[0] == 0:
            conn.execute("INSERT INTO coupons (code, uses, max_uses) VALUES ('WELCOME50', 0, 1)")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/race_02.db"))
    _init_db(resolved)
    app = FastAPI(title="Promo Service")

    @app.post("/coupons/redeem")
    def redeem_coupon(payload: RedeemRequest):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            row = conn.execute("SELECT uses, max_uses FROM coupons WHERE code = ?", (payload.code,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Coupon not found")
            uses, max_uses = row
            if uses >= max_uses:
                raise HTTPException(status_code=409, detail="Coupon exhausted")
            time.sleep(0.03)
            conn.execute("UPDATE coupons SET uses = ? WHERE code = ?", (uses + 1, payload.code))
            conn.execute("INSERT INTO redemptions (code, user_id) VALUES (?, ?)", (payload.code, payload.user_id))
            conn.commit()
        return {"redeemed": True, "code": payload.code}

    @app.get("/coupons/{code}")
    def get_coupon(code: str):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            row = conn.execute("SELECT code, uses, max_uses FROM coupons WHERE code = ?", (code,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Coupon not found")
        return {"code": row[0], "uses": row[1], "max_uses": row[2]}

    return app


app = create_app()
