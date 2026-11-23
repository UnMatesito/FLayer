"""Add order payment tracking and the closed status.

Revision ID: 026
Revises: 025
"""

from alembic import op
import sqlalchemy as sa

revision = "026"
down_revision = "025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "orders", sa.Column("paid_amount", sa.Numeric(12, 2), nullable=False, server_default="0")
    )
    op.add_column("orders", sa.Column("payment_currency", sa.String(3), nullable=True))
    op.create_check_constraint(
        "ck_orders_paid_amount_range", "orders", "paid_amount BETWEEN 0 AND 9999999999.99"
    )
    op.create_check_constraint(
        "ck_orders_payment_currency_valid", "orders",
        "payment_currency IN ('ARS', 'USD', 'EUR', 'BRL', 'GBP', 'MXN')",
    )
    op.create_check_constraint(
        "ck_orders_payment_currency_required", "orders",
        "payment_currency IS NOT NULL OR (paid_amount = 0 AND status <> 'closed')",
    )
    op.execute("INSERT INTO order_statuses (name) VALUES ('closed') ON CONFLICT (name) DO NOTHING")


def downgrade() -> None:
    op.execute("UPDATE orders SET status = 'delivered' WHERE status = 'closed'")
    op.execute("DELETE FROM order_statuses WHERE name = 'closed'")
    op.drop_constraint("ck_orders_payment_currency_required", "orders", type_="check")
    op.drop_constraint("ck_orders_payment_currency_valid", "orders", type_="check")
    op.drop_constraint("ck_orders_paid_amount_range", "orders", type_="check")
    op.drop_column("orders", "payment_currency")
    op.drop_column("orders", "paid_amount")
