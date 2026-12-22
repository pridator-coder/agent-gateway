"""add requested_at server default

Revision ID: afdb8a334e9a
Revises: f57e3243943c
Create Date: 2026-12-23 04:46:31.046978

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'afdb8a334e9a'
down_revision: Union[str, Sequence[str], None] = 'f57e3243943c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "tool_calls",
        "requested_at",
        existing_type=sa.DateTime(timezone=True),
        existing_nullable=False,
        server_default=sa.text("now()"),
    )


def downgrade() -> None:
    op.alter_column(
        "tool_calls",
        "requested_at",
        existing_type=sa.DateTime(timezone=True),
        existing_nullable=False,
        server_default=None,
    )