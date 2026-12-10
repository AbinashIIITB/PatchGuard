import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel


class RoleUpdate(BaseModel):
    role: str


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS org_admins (user_id INTEGER NOT NULL, org_id INTEGER NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS projects (id INTEGER PRIMARY KEY, org_id INTEGER NOT NULL, name TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS project_members (project_id INTEGER NOT NULL, member_id INTEGER NOT NULL, role TEXT NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
            conn.executemany("INSERT INTO org_admins (user_id, org_id) VALUES (?, ?)", [(10, 1), (20, 2)])
            conn.executemany("INSERT INTO projects (id, org_id, name) VALUES (?, ?, ?)", [(100, 1, "Acme Alpha"), (200, 2, "Rival Beta")])
            conn.executemany(
                "INSERT INTO project_members (project_id, member_id, role) VALUES (?, ?, ?)",
                [(100, 11, "viewer"), (200, 21, "viewer")],
            )
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/idor_06.db"))
    _init_db(resolved)
    app = FastAPI(title="Project RBAC")

    @app.patch("/projects/{project_id}/members/{member_id}")
    def update_member_role(project_id: int, member_id: int, payload: RoleUpdate, x_user_id: int = Header(...)):
        with sqlite3.connect(resolved) as conn:
            is_any_admin = conn.execute("SELECT 1 FROM org_admins WHERE user_id = ?", (x_user_id,)).fetchone()
            if is_any_admin is None:
                raise HTTPException(status_code=403, detail="Admin role required")
            cur = conn.execute(
                "UPDATE project_members SET role = ? WHERE project_id = ? AND member_id = ?",
                (payload.role, project_id, member_id),
            )
            conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Project member not found")
        return {"project_id": project_id, "member_id": member_id, "role": payload.role}

    @app.get("/projects/{project_id}/members/{member_id}")
    def get_member(project_id: int, member_id: int):
        with sqlite3.connect(resolved) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT project_id, member_id, role FROM project_members WHERE project_id = ? AND member_id = ?",
                (project_id, member_id),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        return dict(row)

    return app


app = create_app()
