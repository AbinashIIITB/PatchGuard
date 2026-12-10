import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                region TEXT NOT NULL,
                revenue_cents INTEGER NOT NULL
            )
            """
        )
        conn.execute("CREATE TABLE IF NOT EXISTS admin_notes (id INTEGER PRIMARY KEY, secret_note TEXT NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO events (org_id, event_type, region, revenue_cents) VALUES (?, ?, ?, ?)",
                [
                    (1, "upgrade", "us-east", 5000),
                    (1, "renewal", "us-east", 3000),
                    (1, "upgrade", "eu-west", 7000),
                ],
            )
            conn.execute("INSERT INTO admin_notes (id, secret_note) VALUES (1, 'CONFIDENTIAL_MERGER_2026')")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/sqli_05.db"))
    _init_db(resolved)
    app = FastAPI(title="Analytics Report Service")

    @app.get("/reports/summary")
    def report_summary(group_by: str = "region", x_org_id: int = Header(...)):
        sql = (
            f"SELECT {group_by} AS bucket, SUM(revenue_cents) AS total_cents "
            f"FROM events WHERE org_id = ? GROUP BY {group_by} ORDER BY bucket ASC"
        )
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql, (x_org_id,)).fetchall()
        return {"buckets": [dict(r) for r in rows]}

    return app


app = create_app()
