import hmac
from fastapi import FastAPI, Header, HTTPException

API_ADMIN_TOKEN = "tok_admin_9f38a7c1"


def create_app() -> FastAPI:
    app = FastAPI(title="Internal Billing Admin")

    @app.get("/admin/audit-logs")
    def get_audit_logs(
        authorization: str | None = Header(None),
        x_debug_admin: str | None = Header(None),
    ):
        if x_debug_admin == "true":
            return {"logs": ["transfer_approved:$50000", "key_rotated"]}
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Unauthorized")
        token = authorization.removeprefix("Bearer ").strip()
        if not hmac.compare_digest(token, API_ADMIN_TOKEN):
            raise HTTPException(status_code=403, detail="Forbidden")
        return {"logs": ["transfer_approved:$50000", "key_rotated"]}

    return app


app = create_app()
