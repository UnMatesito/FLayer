from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, field_validator

VALID_TRANSITIONS: dict[str, set[str]] = {
    "new": {"quoting", "ready", "cancelled"},
    "quoting": {"printing", "cancelled"},
    "printing": {"ready", "cancelled"},
    "ready": {"delivered", "cancelled"},
    "delivered": set(),
    "cancelled": set(),
}


class StatusUpdateRequest(BaseModel):
    status: str
    filament_id: UUID | None = None
    grams: float | None = None
    printer_id: UUID | None = None

    @field_validator("status")
    @classmethod
    def status_not_empty(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Status must not be empty")
        return stripped


class StatusUpdateResponse(BaseModel):
    id: UUID
    status: str

    model_config = {"from_attributes": True}


class OrderStatusResponse(BaseModel):
    id: UUID
    name: str

    model_config = {"from_attributes": True}


class OrderStatusHistoryEntry(BaseModel):
    id: UUID
    order_id: UUID
    from_status: str
    to_status: str
    changed_by_user_id: UUID
    changed_by_name: str
    created_at: datetime

    model_config = {"from_attributes": True}
