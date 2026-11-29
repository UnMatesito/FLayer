"""Create and revoke public order-form links for one operator."""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import Select, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.store_token import StoreToken
from backend.models.user import User

MAX_TOKEN_ATTEMPTS = 3
STORE_TOKEN_LIFETIME = timedelta(hours=2)


def active_store_token_query() -> Select[tuple[StoreToken]]:
    cutoff = datetime.now(timezone.utc) - STORE_TOKEN_LIFETIME
    return select(StoreToken).where(
        StoreToken.revoked_at.is_(None),
        StoreToken.created_at > cutoff,
    )


class StoreTokenService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def latest_active(self, user_id: uuid.UUID) -> StoreToken | None:
        result = await self.db.execute(
            active_store_token_query()
            .where(StoreToken.user_id == user_id)
            .order_by(StoreToken.created_at.desc(), StoreToken.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def create(self, user_id: uuid.UUID) -> StoreToken:
        for attempt in range(MAX_TOKEN_ATTEMPTS):
            try:
                await self._lock_operator(user_id)
                link = StoreToken(
                    user_id=user_id,
                    token=uuid.uuid4().hex,
                    created_at=datetime.now(timezone.utc),
                )
                self.db.add(link)
                await self.db.commit()
                return link
            except IntegrityError:
                await self.db.rollback()
                if attempt == MAX_TOKEN_ATTEMPTS - 1:
                    raise
            except Exception:
                await self.db.rollback()
                raise
        raise RuntimeError("Token creation failed")

    async def rotate(self, user_id: uuid.UUID) -> StoreToken:
        for attempt in range(MAX_TOKEN_ATTEMPTS):
            try:
                await self._lock_operator(user_id)
                await self.db.execute(
                    update(StoreToken)
                    .where(StoreToken.user_id == user_id, StoreToken.revoked_at.is_(None))
                    .values(revoked_at=datetime.now(timezone.utc))
                )
                link = StoreToken(
                    user_id=user_id,
                    token=uuid.uuid4().hex,
                    created_at=datetime.now(timezone.utc),
                )
                self.db.add(link)
                await self.db.commit()
                return link
            except IntegrityError:
                await self.db.rollback()
                if attempt == MAX_TOKEN_ATTEMPTS - 1:
                    raise
            except Exception:
                await self.db.rollback()
                raise
        raise RuntimeError("Token rotation failed")

    async def _lock_operator(self, user_id: uuid.UUID) -> None:
        # Serialize token writes before rotation takes its revocation snapshot.
        await self.db.execute(select(User.id).where(User.id == user_id).with_for_update())
