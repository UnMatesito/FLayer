from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.store_token import StoreToken
from backend.services.store_token_service import active_store_token_query


async def resolve_user_id_from_token(
    token: str | None,
    db: AsyncSession,
) -> UUID:
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid store token",
        )

    result = await db.execute(
        active_store_token_query().where(StoreToken.token == token)
    )
    store_token = result.scalar_one_or_none()

    if store_token is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid store token",
        )

    return store_token.user_id
