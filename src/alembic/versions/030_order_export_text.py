"""Add customer-facing quote text to orders.

Revision ID: 030
Revises: 029
"""

from alembic import op
import sqlalchemy as sa

revision = "030"
down_revision = "029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("quote_notes", sa.Text(), nullable=True))
    op.add_column("orders", sa.Column("payment_agreement", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "payment_agreement")
    op.drop_column("orders", "quote_notes")
