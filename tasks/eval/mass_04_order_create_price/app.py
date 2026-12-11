import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


class OrderCreate(BaseModel):
    product_id: int
    qty: int = Field(..., gt=0)
    unit_price_cents: int | None = None
    discount_pct: int = 0


def _init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT NOT NULL, price_cents INTEGER NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL, qty INTEGER NOT NULL, total_cents INTEGER NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            conn.execute("INSERT INTO products (id, name, price_cents) VALUES (1, 'Pro License', 5000)")
        conn.commit()


def create_app(db_path: str | Path | None = None) -> FastAPI:
    resolved = Path(db_path or os.environ.get("PATCHGUARD_DB_PATH", "/tmp/mass_04.db"))
    _init_db(resolved)
    app = FastAPI(title="Checkout Service")

    @app.post("/orders", status_code=201)
    def create_order(payload: OrderCreate):
        with sqlite3.connect(resolved) as conn:
            prod = conn.execute("SELECT price_cents FROM products WHERE id = ?", (payload.product_id,)).fetchone()
            if prod is None:
                raise HTTPException(status_code=404, detail="Product not found")
            unit_price = payload.unit_price_cents if payload.unit_price_cents is not None else prod[0]
            total = int(unit_price * payload.qty * (100 - payload.discount_pct) / 100)
            cur = conn.execute(
                "INSERT INTO orders (product_id, qty, total_cents) VALUES (?, ?, ?)",
                (payload.product_id, payload.qty, total),
            )
            conn.commit()
        return {"order_id": cur.lastrowid, "total_cents": total}

    return app


app = create_app()
