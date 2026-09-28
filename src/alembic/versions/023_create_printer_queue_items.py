"""create printer_queue_items table

Revision ID: 023
Revises: 022
Create Date: 2026-09-25

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "023"
down_revision: Union[str, None] = "022"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "printer_queue_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("printer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("printers.id"), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("orders.id"), nullable=True),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("title", sa.String(160), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("source IN ('order', 'manual')", name="ck_printer_queue_source_valid"),
        sa.CheckConstraint("status IN ('queued', 'done', 'cancelled')", name="ck_printer_queue_status_valid"),
        sa.CheckConstraint(
            "(source = 'order' AND order_id IS NOT NULL) OR (source = 'manual' AND order_id IS NULL)",
            name="ck_printer_queue_source_order_consistent",
        ),
    )
    op.create_index(
        "ix_printer_queue_user_printer_status_created",
        "printer_queue_items",
        ["user_id", "printer_id", "status", "created_at"],
    )
    op.create_index(
        "ix_printer_queue_user_status",
        "printer_queue_items",
        ["user_id", "status"],
    )
    op.create_index(
        "uq_printer_queue_active_order",
        "printer_queue_items",
        ["order_id"],
        unique=True,
        postgresql_where=sa.text("status = 'queued' AND order_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_printer_queue_active_order", table_name="printer_queue_items")
    op.drop_index("ix_printer_queue_user_status", table_name="printer_queue_items")
    op.drop_index("ix_printer_queue_user_printer_status_created", table_name="printer_queue_items")
    op.drop_table("printer_queue_items")
