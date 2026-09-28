from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import get_current_user
from backend.database import get_db
from backend.models.user import User
from backend.schemas.printer_queue import (
    EligibleOrderResponse,
    PrinterQueueBoardResponse,
    QueueItemCreate,
    QueueItemMove,
    QueueItemResponse,
    QueueItemStatusUpdate,
)
from backend.services.printer_queue_service import printer_queue_service

router = APIRouter()


@router.get("/api/printer-queue", response_model=PrinterQueueBoardResponse)
async def get_printer_queue(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PrinterQueueBoardResponse:
    return await printer_queue_service.build_board(db, current_user.id)


@router.get("/api/printer-queue/eligible-orders", response_model=list[EligibleOrderResponse])
async def list_eligible_orders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[EligibleOrderResponse]:
    return await printer_queue_service.list_eligible_orders(db, current_user.id)


@router.post("/api/printer-queue/items", response_model=QueueItemResponse, status_code=status.HTTP_201_CREATED)
async def create_queue_item(
    body: QueueItemCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> QueueItemResponse:
    return await printer_queue_service.create_item(
        db=db,
        user_id=current_user.id,
        printer_id=body.printer_id,
        order_id=body.order_id,
        title=body.title,
        notes=body.notes,
    )


@router.patch("/api/printer-queue/items/{item_id}/move", response_model=QueueItemResponse)
async def move_queue_item(
    item_id: UUID,
    body: QueueItemMove,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> QueueItemResponse:
    return await printer_queue_service.move_item(db, current_user.id, item_id, body.printer_id)


@router.patch("/api/printer-queue/items/{item_id}/status", response_model=QueueItemResponse)
async def update_queue_item_status(
    item_id: UUID,
    body: QueueItemStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> QueueItemResponse:
    return await printer_queue_service.update_item_status(db, current_user.id, item_id, body.status)
