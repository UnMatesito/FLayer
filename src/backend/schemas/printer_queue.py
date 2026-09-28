from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, field_validator, model_validator


class QueuePrinterResponse(BaseModel):
    id: UUID
    name: str
    image_url: str | None = None

    model_config = {"from_attributes": True}


class QueueItemResponse(BaseModel):
    id: UUID
    printer_id: UUID
    source: Literal["order", "manual"]
    order_id: UUID | None = None
    title: str
    customer_name: str | None = None
    order_description: str | None = None
    notes: str | None = None
    status: Literal["queued", "done", "cancelled"]
    created_at: datetime
    updated_at: datetime


class PrinterQueueResponse(BaseModel):
    printer: QueuePrinterResponse
    items: list[QueueItemResponse]


class PrinterQueueBoardResponse(BaseModel):
    printers: list[PrinterQueueResponse]


class EligibleOrderResponse(BaseModel):
    id: UUID
    short_id: str
    customer_name: str
    description: str
    updated_at: datetime


class QueueItemCreate(BaseModel):
    printer_id: UUID
    order_id: UUID | None = None
    title: str | None = None
    notes: str | None = None

    @field_validator("title", "notes")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        if v is None:
            return None
        stripped = v.strip()
        return stripped or None

    @model_validator(mode="after")
    def validate_source_payload(self) -> "QueueItemCreate":
        if self.order_id is None and not self.title:
            raise ValueError("Manual queue items require a title")
        return self


class QueueItemMove(BaseModel):
    printer_id: UUID


class QueueItemStatusUpdate(BaseModel):
    status: Literal["done", "cancelled"]
