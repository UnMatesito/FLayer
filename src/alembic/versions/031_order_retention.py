"""Add bounded order-input retention state without running cleanup.

Revision ID: 031
Revises: 030
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "031"
down_revision = "030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("retention_due_at", sa.DateTime(timezone=True)))
    op.add_column("orders", sa.Column("production_inputs_removed_at", sa.DateTime(timezone=True)))
    op.create_table(
        "order_attachment_deletions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("origin_order_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("backend_identity", sa.String(80), nullable=False),
        sa.Column("storage_key", sa.String(100), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("last_error_code", sa.String(60)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("backend_identity", "storage_key", name="uq_order_attachment_deletion_key"),
        sa.CheckConstraint(
            "state IN ('pending', 'claimed', 'retry', 'held_reference', 'done')",
            name="ck_order_attachment_deletion_state",
        ),
    )
    op.create_table(
        "order_retention_backfill",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("high_water_created_at", sa.DateTime(), nullable=False),
        sa.Column("high_water_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cursor_created_at", sa.DateTime()),
        sa.Column("cursor_id", postgresql.UUID(as_uuid=True)),
        sa.Column("completed", sa.Boolean(), nullable=False),
    )
    op.execute(
        "CREATE INDEX ix_orders_retention_due ON orders (retention_due_at, id) "
        "WHERE status IN ('closed', 'cancelled') AND retention_due_at IS NOT NULL "
        "AND production_inputs_removed_at IS NULL"
    )
    op.execute(
        "CREATE INDEX ix_orders_retention_backfill ON orders (created_at, id) "
        "WHERE status IN ('closed', 'cancelled') AND retention_due_at IS NULL "
        "AND production_inputs_removed_at IS NULL"
    )
    op.execute(
        "CREATE INDEX ix_order_status_history_latest ON order_status_history "
        "(order_id, created_at DESC, id DESC)"
    )
    op.execute("CREATE INDEX ix_orders_files_storage_keys ON orders USING gin ((files::jsonb) jsonb_path_ops)")
    op.create_index("ix_order_deletions_claim", "order_attachment_deletions", ["state", "next_attempt_at", "id"])
    op.create_index("ix_order_deletions_lease", "order_attachment_deletions", ["state", "lease_until", "id"])
    op.execute(
        "CREATE INDEX ix_order_deletions_active_created ON order_attachment_deletions (created_at) "
        "WHERE state <> 'done'"
    )
    op.create_index("ix_order_deletions_origin", "order_attachment_deletions", ["origin_order_id"])


def downgrade() -> None:
    op.drop_index("ix_order_deletions_active_created", table_name="order_attachment_deletions")
    op.drop_index("ix_order_deletions_origin", table_name="order_attachment_deletions")
    op.drop_index("ix_order_deletions_lease", table_name="order_attachment_deletions")
    op.drop_index("ix_order_deletions_claim", table_name="order_attachment_deletions")
    op.drop_index("ix_orders_files_storage_keys", table_name="orders")
    op.drop_index("ix_order_status_history_latest", table_name="order_status_history")
    op.drop_index("ix_orders_retention_backfill", table_name="orders")
    op.drop_index("ix_orders_retention_due", table_name="orders")
    op.drop_table("order_retention_backfill")
    op.drop_table("order_attachment_deletions")
    op.drop_column("orders", "production_inputs_removed_at")
    op.drop_column("orders", "retention_due_at")
