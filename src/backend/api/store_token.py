from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from backend.api.deps import get_current_user
from backend.config import settings
from backend.database import get_db
from backend.models.user import User
from backend.services.store_token_service import StoreTokenService

router = APIRouter()


class StoreTokenResponse(BaseModel):
    token: str
    url: str

    model_config = {"from_attributes": True}


@router.get("/api/store-token", response_model=StoreTokenResponse)
async def get_store_token(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StoreTokenResponse:
    service = StoreTokenService(db)
    store_token = await service.latest_active(current_user.id)
    if store_token is None:
        store_token = await service.create(current_user.id)

    frontend_url = settings.frontend_url.rstrip("/")
    url = f"{frontend_url}/order-form?token={store_token.token}"

    return StoreTokenResponse(token=store_token.token, url=url)


@router.post(
    "/api/store-token",
    response_model=StoreTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_store_token(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StoreTokenResponse:
    store_token = await StoreTokenService(db).create(current_user.id)
    url = f"{settings.frontend_url.rstrip('/')}/order-form?token={store_token.token}"
    return StoreTokenResponse(token=store_token.token, url=url)


@router.post("/api/store-token/regenerate", response_model=StoreTokenResponse)
async def regenerate_store_token(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StoreTokenResponse:
    store_token = await StoreTokenService(db).rotate(current_user.id)

    frontend_url = settings.frontend_url.rstrip("/")
    url = f"{frontend_url}/order-form?token={store_token.token}"

    return StoreTokenResponse(token=store_token.token, url=url)
