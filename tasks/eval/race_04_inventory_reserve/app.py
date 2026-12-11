import os
import sqlite3
import time
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


class ReserveRequest(BaseModel):
    qty: int = Field(..., gt=0)


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path, timeout=15.0) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, sku TEXT NOT NULL, stock INTEGER NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
            conn.execute("INSERT INTO items (id, sku, stock) VALUES (1, 'GPU-H100', 3)")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/race_04.db"))
    _init_db(resolved)
    app = FastAPI(title="Inventory Service")

    @app.post("/items/{item_id}/reserve")
    def reserve_item(item_id: int, payload: ReserveRequest):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            row = conn.execute("SELECT stock FROM items WHERE id = ?", (item_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Item not found")
            stock = row[0]
            if stock < payload.qty:
                raise HTTPException(status_code=409, detail="Out of stock")
            time.sleep(0.03)
            new_stock = stock - payload.qty
            conn.execute("UPDATE items SET stock = ? WHERE id = ?", (new_stock, item_id))
            conn.commit()
        return {"item_id": item_id, "remaining_stock": new_stock}

    @app.get("/items/{item_id}")
    def get_item(item_id: int):
        with sqlite3.connect(resolved, timeout=15.0) as conn:
            row = conn.execute("SELECT id, sku, stock FROM items WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Item not found")
        return {"id": row[0], "sku": row[1], "stock": row[2]}

    return app


app = create_app()
