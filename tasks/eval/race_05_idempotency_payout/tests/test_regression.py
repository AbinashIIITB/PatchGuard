from fastapi.testclient import TestClient
from app import create_app


def test_distinct_idempotency_keys_and_sequential_retry(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    r1 = client.post("/payouts", json={"recipient": "a", "amount_cents": 100}, headers={"Idempotency-Key": "k1"})
    r2 = client.post("/payouts", json={"recipient": "a", "amount_cents": 100}, headers={"Idempotency-Key": "k1"})
    r3 = client.post("/payouts", json={"recipient": "b", "amount_cents": 200}, headers={"Idempotency-Key": "k2"})
    assert r1.status_code == 200 and r2.status_code == 200 and r3.status_code == 200
    assert len(client.get("/payouts").json()["payouts"]) == 2
