"""Allow independent form links per operator.

Revision ID: 028
Revises: 027
"""

from alembic import op
import sqlalchemy as sa

revision = "028"
down_revision = "027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("store_tokens_user_id_key", "store_tokens", type_="unique")
    op.add_column(
        "store_tokens",
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "CREATE INDEX ix_store_tokens_latest_active "
        "ON store_tokens (user_id, created_at DESC, id DESC) "
        "WHERE revoked_at IS NULL"
    )


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (
            SELECT 1 FROM store_tokens GROUP BY user_id HAVING count(*) > 1
          ) THEN
            RAISE EXCEPTION 'Cannot downgrade: multiple store tokens exist for an operator';
          END IF;
        END $$;
    """)
    op.drop_index("ix_store_tokens_latest_active", table_name="store_tokens")
    op.drop_column("store_tokens", "revoked_at")
    op.create_unique_constraint("store_tokens_user_id_key", "store_tokens", ["user_id"])
