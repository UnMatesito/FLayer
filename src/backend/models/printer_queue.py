import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class PrinterQueueItem(Base):
    __tablename__ = "printer_queue_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID, primary_key=True, server_default=func.gen_random_uuid(), default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID, ForeignKey("users.id"), nullable=False)
    printer_id: Mapped[uuid.UUID] = mapped_column(UUID, ForeignKey("printers.id"), nullable=False)
    order_id: Mapped[uuid.UUID | None] = mapped_column(UUID, ForeignKey("orders.id"), nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str | None] = mapped_column(String(160), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued", server_default="queued")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("source IN ('order', 'manual')", name="ck_printer_queue_source_valid"),
        CheckConstraint("status IN ('queued', 'done', 'cancelled')", name="ck_printer_queue_status_valid"),
        CheckConstraint(
            "(source = 'order' AND order_id IS NOT NULL) OR (source = 'manual' AND order_id IS NULL)",
            name="ck_printer_queue_source_order_consistent",
        ),
        Index(
            "ix_printer_queue_user_printer_status_created",
            "user_id",
            "printer_id",
            "status",
            "created_at",
        ),
        Index("ix_printer_queue_user_status", "user_id", "status"),
        Index(
            "uq_printer_queue_active_order",
            "order_id",
            unique=True,
            postgresql_where=text("status = 'queued' AND order_id IS NOT NULL"),
        ),
    )
