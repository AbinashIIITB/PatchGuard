import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel


class TicketPatch(BaseModel):
    title: str | None = None
    description: str | None = None
    internal_priority: str | None = None
    refund_approved: bool | None = None


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS tickets (id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL, internal_priority TEXT NOT NULL, refund_approved INTEGER NOT NULL)"
        )
        if conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO tickets (id, owner_id, title, description, internal_priority, refund_approved) VALUES (1, 7, 'Slow export', 'CSV takes 10s', 'P3', 0)"
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/mass_05.db"))
    _init_db(resolved)
    app = FastAPI(title="Customer Tickets")

    @app.patch("/tickets/{ticket_id}")
    def update_ticket(ticket_id: int, payload: TicketPatch, x_user_id: int = Header(...)):
        updates = payload.model_dump(exclude_unset=True)
        if updates:
            set_sql = ", ".join(f"{k} = ?" for k in updates)
            vals = [int(v) if isinstance(v, bool) else v for v in updates.values()]
            with sqlite3.connect(resolved) as conn:
                cur = conn.execute(f"UPDATE tickets SET {set_sql} WHERE id = ? AND owner_id = ?", (*vals, ticket_id, x_user_id))
                conn.commit()
                if cur.rowcount == 0:
                    raise HTTPException(status_code=404, detail="Ticket not found")
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT id, title, description, internal_priority, refund_approved FROM tickets WHERE id = ? AND owner_id = ?", (ticket_id, x_user_id)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Ticket not found")
        return dict(row)

    return app


app = create_app()
