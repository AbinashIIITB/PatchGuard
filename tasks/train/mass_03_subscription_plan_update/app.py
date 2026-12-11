import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header
from pydantic import BaseModel


class OrgSettingsUpdate(BaseModel):
    company_name: str | None = None
    locale: str | None = None
    plan_tier: str | None = None
    credit_balance: int | None = None


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS orgs (id INTEGER PRIMARY KEY, company_name TEXT NOT NULL, locale TEXT NOT NULL, plan_tier TEXT NOT NULL, credit_balance INTEGER NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM orgs").fetchone()[0] == 0:
            conn.execute("INSERT INTO orgs (id, company_name, locale, plan_tier, credit_balance) VALUES (1, 'Acme', 'en-US', 'free', 100)")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/mass_03.db"))
    _init_db(resolved)
    app = FastAPI(title="Org Settings")

    @app.patch("/orgs/settings")
    def update_settings(payload: OrgSettingsUpdate, x_org_id: int = Header(...)):
        updates = payload.model_dump(exclude_unset=True)
        if updates:
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            with sqlite3.connect(resolved) as conn:
                conn.execute(f"UPDATE orgs SET {set_clause} WHERE id = ?", (*updates.values(), x_org_id))
                conn.commit()
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT id, company_name, locale, plan_tier, credit_balance FROM orgs WHERE id = ?", (x_org_id,)).fetchone()
        return dict(row)

    return app


app = create_app()
