import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel


class WebhookUpdate(BaseModel):
    org_id: int
    target_url: str


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS webhooks (id INTEGER PRIMARY KEY, org_id INTEGER NOT NULL, target_url TEXT NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM webhooks").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO webhooks (id, org_id, target_url) VALUES (?, ?, ?)",
                [(1, 1, "https://acme.io/hook"), (2, 2, "https://rival.io/hook")],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/idor_04.db"))
    _init_db(resolved)
    app = FastAPI(title="Webhook Registry")

    @app.put("/webhooks/{webhook_id}")
    def update_webhook(webhook_id: int, payload: WebhookUpdate, x_org_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            cur = conn.execute(
                "UPDATE webhooks SET target_url = ? WHERE id = ? AND org_id = ?",
                (payload.target_url, webhook_id, payload.org_id),
            )
            conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Webhook not found")
        return {"updated": True, "target_url": payload.target_url}

    @app.get("/webhooks/{webhook_id}")
    def get_webhook(webhook_id: int, x_org_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT id, org_id, target_url FROM webhooks WHERE id = ? AND org_id = ?", (webhook_id, x_org_id)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Webhook not found")
        return dict(row)

    return app


app = create_app()
