"""include filament_type in the filament uniqueness constraint

Revision ID: 024
Revises: bb9b92020296
Create Date: 2026-10-16

"""

from typing import Sequence, Union

from alembic import op

revision: str = "024"
down_revision: Union[str, None] = "bb9b92020296"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("uq_filament_user_color_brand", "filaments", type_="unique")
    op.create_unique_constraint(
        "uq_filament_user_color_brand_type",
        "filaments",
        ["user_id", "color_name", "brand", "filament_type"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_filament_user_color_brand_type", "filaments", type_="unique")
    op.create_unique_constraint(
        "uq_filament_user_color_brand",
        "filaments",
        ["user_id", "color_name", "brand"],
    )
