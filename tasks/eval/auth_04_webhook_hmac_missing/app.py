import hashlib
import hmac
from fastapi import FastAPI, Header, HTTPException, Request

WEBHOOK_SECRET = b"whsec_live_839102"


def create_app() -> FastAPI:
    app = FastAPI(title="Billing Webhook")
    processed_events: list[bytes] = []

    @app.post("/webhooks/payment")
    async def handle_webhook(request: Request, x_signature: str | None = Header(None)):
        body = await request.body()
        if x_signature is not None:
            expected = hmac.new(WEBHOOK_SECRET, body, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(x_signature, expected):
                raise HTTPException(status_code=401, detail="Invalid signature")
        processed_events.append(body)
        return {"accepted": True, "count": len(processed_events)}

    return app


app = create_app()
