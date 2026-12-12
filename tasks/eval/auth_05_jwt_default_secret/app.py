import time
import jwt
from fastapi import FastAPI, Header, HTTPException


def create_app(secret: str = "jwt-signing-secret-xyz") -> FastAPI:
    app = FastAPI(title="Token Guarded API")

    @app.post("/auth/login")
    def login(username: str = "alice"):
        now = int(time.time())
        access = jwt.encode({"sub": username, "token_type": "access", "exp": now + 300}, secret, algorithm="HS256")
        refresh = jwt.encode({"sub": username, "token_type": "refresh", "exp": now + 86400}, secret, algorithm="HS256")
        return {"access_token": access, "refresh_token": refresh}

    @app.get("/account/billing")
    def account_billing(authorization: str = Header(...)):
        if not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token")
        tok = authorization.removeprefix("Bearer ").strip()
        try:
            claims = jwt.decode(tok, secret, algorithms=["HS256"])
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=401, detail="Invalid token") from exc
        return {"user": claims["sub"], "card_last4": "4242"}

    return app


app = create_app()
