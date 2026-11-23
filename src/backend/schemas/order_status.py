from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, field_validator

from backend.models.order_status import OrderStatuses, Order_statuses, OrderStatusEnum

__all__ = [
    "OrderStatuses",
    "Order_statuses",
    "OrderStatusEnum",
    "VALID_TRANSITIONS",
    "StatusUpdateRequest",
    "StatusUpdateResponse",
    "OrderStatusResponse",
    "OrderStatusHistoryEntry",
]

VALID_TRANSITIONS: dict[OrderStatuses, set[OrderStatuses]] = {
    OrderStatuses.NEW: {OrderStatuses.QUOTING, OrderStatuses.READY, OrderStatuses.CANCELLED},
    OrderStatuses.QUOTING: {OrderStatuses.PRINTING, OrderStatuses.CANCELLED},
    OrderStatuses.PRINTING: {OrderStatuses.READY, OrderStatuses.CANCELLED},
    OrderStatuses.READY: {OrderStatuses.DELIVERED, OrderStatuses.CANCELLED},
    OrderStatuses.DELIVERED: {OrderStatuses.CLOSED},
    OrderStatuses.CLOSED: set(),
    OrderStatuses.CANCELLED: set(),
}


class StatusUpdateRequest(BaseModel):
    status: OrderStatuses
    filament_id: UUID | None = None
    grams: float | None = None
    printer_id: UUID | None = None

    @field_validator("status", mode="before")
    @classmethod
    def status_not_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped:
                raise ValueError("Status must not be empty")
            return stripped
        return v


class StatusUpdateResponse(BaseModel):
    id: UUID
    status: OrderStatuses | str

    model_config = {"from_attributes": True}


class OrderStatusResponse(BaseModel):
    id: UUID
    name: str

    model_config = {"from_attributes": True}


class OrderStatusHistoryEntry(BaseModel):
    id: UUID
    order_id: UUID
    from_status: OrderStatuses | str
    to_status: OrderStatuses | str
    changed_by_user_id: UUID
    changed_by_name: str
    created_at: datetime

    model_config = {"from_attributes": True}
