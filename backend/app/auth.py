from datetime import datetime, timedelta, timezone

from fastapi import Header, HTTPException
from jose import JWTError, jwt

from app.config import settings

ALGORITHM = "HS256"


def create_access_token(subject: str) -> str:
    expiry = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_access_token_minutes)
    return jwt.encode({"sub": subject, "exp": expiry}, settings.app_secret_key, algorithm=ALGORITHM)


def authenticate(authorization: str | None = Header(default=None), x_api_key: str | None = Header(default=None)):
    if not settings.api_key:
        return "local"
    if x_api_key and x_api_key == settings.api_key:
        return "api-key"
    if authorization and authorization.startswith("Bearer "):
        try:
            claims = jwt.decode(authorization[7:], settings.app_secret_key, algorithms=[ALGORITHM])
            if claims.get("sub"):
                return claims["sub"]
        except JWTError:
            pass
    raise HTTPException(status_code=401, detail="A valid API key or JWT bearer token is required")
