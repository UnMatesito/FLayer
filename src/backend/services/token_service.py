from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Request, Response
from jose import jwt

from backend.config import settings
from backend.models.user import User

COOKIE_KEY = "access_token"


def create_access_token(user: User, otp_verified: bool = False) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "otp_verified": otp_verified,
        "exp": expire,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT. Raises `JWTError` when invalid or expired."""
    return jwt.decode(
        token, settings.secret_key, algorithms=[settings.jwt_algorithm]
    )


def get_token_from_request(request: Request) -> str | None:
    token = request.cookies.get(COOKIE_KEY)
    if token:
        return token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:]
    return None


def set_token_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=COOKIE_KEY,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=settings.jwt_expire_minutes * 60,
        path="/api",
    )


def clear_token_cookie(response: Response) -> None:
    response.set_cookie(
        key=COOKIE_KEY,
        value="",
        httponly=True,
        samesite="lax",
        max_age=0,
        path="/api",
    )
