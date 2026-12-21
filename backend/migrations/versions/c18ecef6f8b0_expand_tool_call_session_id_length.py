"""expand tool call session id length

Revision ID: c18ecef6f8b0
Revises: f9ab012ce37a
Create Date: 2026-12-22 02:09:14.032702

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c18ecef6f8b0'
down_revision: Union[str, Sequence[str], None] = 'f9ab012ce37a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "tool_calls",
        "session_id",
        existing_type=sa.String(length=64),
        type_=sa.String(length=100),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "tool_calls",
        "session_id",
        existing_type=sa.String(length=100),
        type_=sa.String(length=64),
        existing_nullable=False,
    )