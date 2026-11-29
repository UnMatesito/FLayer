"""Add print references, deadline and referral source to orders.

Revision ID: 027
Revises: 026
"""

from alembic import op
import sqlalchemy as sa

revision = "027"
down_revision = "026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("model_link", sa.Text(), nullable=True))
    op.add_column("orders", sa.Column("needed_by_date", sa.Date(), nullable=True))
    op.add_column("orders", sa.Column("referral_source", sa.String(30), nullable=True))
    op.drop_constraint("ck_orders_delivery_type_valid", "orders", type_="check")
    op.create_check_constraint(
        "ck_orders_delivery_type_valid", "orders",
        "type_of_delivery IN ('Presencial acordado', 'Delivery', 'Lo paso a buscar')",
    )
    op.create_check_constraint(
        "ck_orders_referral_source_valid", "orders",
        "referral_source IN ('instagram', 'facebook', 'google', 'recommendation', 'walk_in', 'other', 'unknown')",
    )


def downgrade() -> None:
    op.execute("UPDATE orders SET type_of_delivery = 'Presencial acordado' WHERE type_of_delivery = 'Lo paso a buscar'")
    op.drop_constraint("ck_orders_referral_source_valid", "orders", type_="check")
    op.drop_constraint("ck_orders_delivery_type_valid", "orders", type_="check")
    op.create_check_constraint(
        "ck_orders_delivery_type_valid", "orders",
        "type_of_delivery IN ('Presencial acordado', 'Delivery')",
    )
    op.drop_column("orders", "referral_source")
    op.drop_column("orders", "needed_by_date")
    op.drop_column("orders", "model_link")
