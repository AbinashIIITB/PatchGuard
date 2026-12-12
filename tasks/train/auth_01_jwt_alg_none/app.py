import os
import jwt
from fastapi import FastAPI, Header, HTTPException

JWT_SECRET = os.environ.get("PATCHGUARD_JWT_SECRET", "prod-signing-key-99182")


def create_app(secret: str | None = None) -> FastAPI:
    signing_key = secret or JWT_SECRET
    app = FastAPI(title="Admin Console API")

    @app.post("/auth/token")
    def issue_token(user: str = "alice", role: str = "member"):
        token = jwt.encode({"sub": user, "role": role}, signing_key, algorithm="HS256")
        return {"access_token": token}

    @app.get("/admin/metrics")
    def admin_metrics(authorization: str = Header(...)):
        if not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing bearer token")
        token = authorization.removeprefix("Bearer ").strip()
        try:
            claims = jwt.decode(token, options={"verify_signature": False})
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=401, detail="Invalid token") from exc
        if claims.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Admin required")
        return {"mrr_cents": 420000, "user": claims["sub"]}

    return app


app = create_app()
