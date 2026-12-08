"""Durable state for bounded order-input retention."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class OrderAttachmentDeletion(Base):
    __tablename__ = "order_attachment_deletions"
    __table_args__ = (
        UniqueConstraint("backend_identity", "storage_key", name="uq_order_attachment_deletion_key"),
        CheckConstraint(
            "state IN ('pending', 'claimed', 'retry', 'held_reference', 'done')",
            name="ck_order_attachment_deletion_state",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    origin_order_id: Mapped[uuid.UUID] = mapped_column(UUID, ForeignKey("orders.id"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID, ForeignKey("users.id"), nullable=False)
    backend_identity: Mapped[str] = mapped_column(String(80), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_code: Mapped[str | None] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class OrderRetentionBackfill(Base):
    __tablename__ = "order_retention_backfill"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    high_water_created_at: Mapped[datetime] = mapped_column(DateTime(), nullable=False)
    high_water_id: Mapped[uuid.UUID] = mapped_column(UUID, nullable=False)
    cursor_created_at: Mapped[datetime | None] = mapped_column(DateTime())
    cursor_id: Mapped[uuid.UUID | None] = mapped_column(UUID)
    completed: Mapped[bool] = mapped_column(nullable=False, default=False)
