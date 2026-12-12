import hashlib
import hmac
from fastapi.testclient import TestClient
from app import WEBHOOK_SECRET, create_app


def test_valid_hmac_signature_accepted_and_bad_rejected(tmp_path):
    client = TestClient(create_app())
    payload = b'{"event":"invoice.paid","amount":500}'
    sig = hmac.new(WEBHOOK_SECRET, payload, hashlib.sha256).hexdigest()
    ok = client.post("/webhooks/payment", content=payload, headers={"X-Signature": sig})
    assert ok.status_code == 200
    assert ok.json()["accepted"] is True

    bad = client.post("/webhooks/payment", content=payload, headers={"X-Signature": "deadbeef"})
    assert bad.status_code == 401
