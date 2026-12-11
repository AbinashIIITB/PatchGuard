from fastapi.testclient import TestClient
from app import create_app


def test_book_distinct_seats_succeeds_and_duplicate_fails(tmp_path):
    client = TestClient(create_app(tmp_path / "db.sqlite"))
    assert client.post("/events/1/book", json={"user_id": 1, "seat_no": "A1"}).status_code == 200
    assert client.post("/events/1/book", json={"user_id": 2, "seat_no": "B1"}).status_code == 200
    assert client.post("/events/1/book", json={"user_id": 3, "seat_no": "A1"}).status_code == 409
