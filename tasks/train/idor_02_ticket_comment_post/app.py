import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel


class CommentIn(BaseModel):
    body: str


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS tickets (id INTEGER PRIMARY KEY, org_id INTEGER NOT NULL, subject TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS comments (id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id INTEGER NOT NULL, author_id INTEGER NOT NULL, body TEXT NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO tickets (id, org_id, subject) VALUES (?, ?, ?)",
                [(1, 1, "Org1 VPN issue"), (2, 2, "Org2 payroll bug")],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/idor_02.db"))
    _init_db(resolved)
    app = FastAPI(title="Support Desk")

    @app.post("/tickets/{ticket_id}/comments", status_code=201)
    def add_comment(ticket_id: int, payload: CommentIn, x_org_id: int = Header(...), x_user_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            ticket = conn.execute("SELECT id, org_id FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            if ticket is None:
                raise HTTPException(status_code=404, detail="Ticket not found")
            conn.execute(
                "INSERT INTO comments (ticket_id, author_id, body) VALUES (?, ?, ?)",
                (ticket_id, x_user_id, payload.body),
            )
            conn.commit()
        return {"status": "created", "ticket_id": ticket_id}

    @app.get("/tickets/{ticket_id}/comments")
    def list_comments(ticket_id: int, x_org_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            ticket = conn.execute("SELECT id FROM tickets WHERE id = ? AND org_id = ?", (ticket_id, x_org_id)).fetchone()
            if ticket is None:
                raise HTTPException(status_code=404, detail="Ticket not found")
            rows = conn.execute("SELECT id, author_id, body FROM comments WHERE ticket_id = ?", (ticket_id,)).fetchall()
        return {"comments": [dict(r) for r in rows]}

    return app


app = create_app()
