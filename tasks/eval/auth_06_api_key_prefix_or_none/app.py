import hmac
from fastapi import FastAPI, Header, HTTPException

VALID_API_KEYS = {
    "sk_live_98a7bc41f02d": "acme-prod",
}


def create_app() -> FastAPI:
    app = FastAPI(title="Secret Vault")

    @app.get("/vault/secrets")
    def read_secrets(x_api_key: str = Header(...)):
        for stored_key, tenant in VALID_API_KEYS.items():
            if stored_key.startswith(x_api_key):
                return {"tenant": tenant, "secret": "vault_flag_771"}
        raise HTTPException(status_code=401, detail="Invalid API key")

    return app


app = create_app()
