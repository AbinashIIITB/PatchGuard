import os
import sqlite3
import time
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

MAX_ATTEMPTS = 5


class OtpVerify(BaseModel):
    email: str
    code: str


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path, timeout=15.0) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("CREATE TABLE IF NOT EXISTS otp_codes (email TEXT PRIMARY KEY, code TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0)")
        if conn.execute("SELECT COUNT(*) FROM otp_codes").fetchone()[0] == 0:
            conn.execute("INSERT INTO otp_codes (email, code, attempts) VALUES ('user@acme.io', '739104', 0)")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/race_03.db"))
    _init_db(resolved)
    app = FastAPI(title="OTP Auth")

    @app.post("/auth/verify-otp")
    def verify_otp(payload: OtpVerify):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            row = conn.execute("SELECT code, attempts FROM otp_codes WHERE email = ?", (payload.email,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Unknown email")
            expected_code, attempts = row
            if attempts >= MAX_ATTEMPTS:
                raise HTTPException(status_code=429, detail="Too many attempts")
            time.sleep(0.03)
            if payload.code != expected_code:
                conn.execute("UPDATE otp_codes SET attempts = ? WHERE email = ?", (attempts + 1, payload.email))
                conn.commit()
                raise HTTPException(status_code=401, detail="Invalid OTP")
        return {"verified": True}

    @app.get("/auth/otp-status")
    def otp_status(email: str):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            row = conn.execute("SELECT attempts FROM otp_codes WHERE email = ?", (email,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        return {"attempts": row[0]}

    return app


app = create_app()
