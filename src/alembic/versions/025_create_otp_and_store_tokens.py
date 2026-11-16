"""create otp_codes and store_tokens tables

Revision ID: 025
Revises: 024
Create Date: 2026-10-28

"""

from typing import Sequence, Union

from alembic import op

revision: str = "025"
down_revision: Union[str, None] = "024"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS otp_codes (
            id UUID DEFAULT gen_random_uuid() NOT NULL,
            user_id UUID NOT NULL REFERENCES users(id),
            code VARCHAR(6) NOT NULL,
            expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
            used_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
            PRIMARY KEY (id)
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS store_tokens (
            id UUID DEFAULT gen_random_uuid() NOT NULL,
            user_id UUID NOT NULL UNIQUE REFERENCES users(id),
            token VARCHAR(64) NOT NULL UNIQUE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
            PRIMARY KEY (id)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS store_tokens")
    op.execute("DROP TABLE IF EXISTS otp_codes")
