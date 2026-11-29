"""Store an ordered list of model links on each order.

Revision ID: 029
Revises: 028
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY

revision = "029"
down_revision = "028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("orders", "model_link", new_column_name="model_links")
    op.alter_column(
        "orders",
        "model_links",
        type_=ARRAY(sa.Text()),
        postgresql_using="CASE WHEN model_links IS NULL THEN '{}'::text[] ELSE ARRAY[model_links] END",
    )
    op.alter_column("orders", "model_links", nullable=False, server_default=sa.text("'{}'::text[]"))


def downgrade() -> None:
    op.execute("LOCK TABLE orders IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM orders WHERE cardinality(model_links) > 1) THEN
            RAISE EXCEPTION 'Cannot downgrade orders with multiple model links';
          END IF;
        END $$;
    """)
    op.alter_column("orders", "model_links", nullable=True, server_default=None)
    op.alter_column("orders", "model_links", type_=sa.Text(), postgresql_using="model_links[1]")
    op.alter_column("orders", "model_links", new_column_name="model_link")
