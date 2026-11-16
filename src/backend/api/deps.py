from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.user import User
from backend.services.token_service import decode_access_token, get_token_from_request


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def _decode_payload(token: str) -> dict:
    try:
        return decode_access_token(token)
    except JWTError:
        raise _unauthorized("Invalid token")


async def _get_user_from_payload(payload: dict, db: AsyncSession) -> User:
    user_id = payload.get("sub")
    if user_id is None:
        raise _unauthorized("Invalid token")

    try:
        user_uuid = UUID(user_id)
    except (TypeError, ValueError):
        raise _unauthorized("Invalid token")

    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalar_one_or_none()
    if user is None:
        raise _unauthorized("User not found")
    return user


def _get_required_token(request: Request) -> str:
    token = get_token_from_request(request)
    if token is None:
        raise _unauthorized("Not authenticated")
    return token


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    payload = _decode_payload(_get_required_token(request))
    return await _get_user_from_payload(payload, db)


async def get_verified_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    payload = _decode_payload(_get_required_token(request))
    if not payload.get("otp_verified"):
        raise _unauthorized("OTP not verified")
    return await _get_user_from_payload(payload, db)
