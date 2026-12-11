import os
import sqlite3
import time
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class BookSeat(BaseModel):
    user_id: int
    seat_no: str


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path, timeout=15.0) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("CREATE TABLE IF NOT EXISTS bookings (id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INTEGER NOT NULL, seat_no TEXT NOT NULL, user_id INTEGER NOT NULL)")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/race_06.db"))
    _init_db(resolved)
    app = FastAPI(title="Ticketing Service")

    @app.post("/events/{event_id}/book")
    def book_seat(event_id: int, payload: BookSeat):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            taken = conn.execute(
                "SELECT id FROM bookings WHERE event_id = ? AND seat_no = ?",
                (event_id, payload.seat_no),
            ).fetchone()
            if taken is not None:
                raise HTTPException(status_code=409, detail="Seat already booked")
            time.sleep(0.03)
            conn.execute(
                "INSERT INTO bookings (event_id, seat_no, user_id) VALUES (?, ?, ?)",
                (event_id, payload.seat_no, payload.user_id),
            )
            conn.commit()
        return {"booked": True, "event_id": event_id, "seat_no": payload.seat_no}

    @app.get("/events/{event_id}/bookings")
    def list_bookings(event_id: int):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT seat_no, user_id FROM bookings WHERE event_id = ?", (event_id,)).fetchall()
        return {"bookings": [dict(r) for r in rows]}

    return app


app = create_app()
