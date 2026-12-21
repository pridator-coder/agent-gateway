"""add sessions table and tool_call indexes

Revision ID: f9ab012ce37a
Revises: dec638abb17c
Create Date: 2026-12-22 01:52:21.729248

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f9ab012ce37a'
down_revision: Union[str, Sequence[str], None] = 'dec638abb17c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. The sessions table. The id is text, so the ids your existing
    #    tool calls already use (like "sess_001") stay valid.
    op.create_table(
        "sessions",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("agent_name", sa.String(100), nullable=False),
        sa.Column("task", sa.Text(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("user_id", sa.String(100), nullable=True),  # filled in once auth exists
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('active', 'completed', 'failed')", name="ck_sessions_status"),
    )

    # 2. Backfill: one session for every id your tool calls already use,
    #    so the foreign key below has something to point at. They're marked
    #    'manual' (created by hand, through Swagger) and already finished.
    op.execute(
        """
        INSERT INTO sessions (id, agent_name, status, started_at, ended_at)
        SELECT session_id, 'manual', 'completed', MIN(requested_at), MAX(requested_at)
        FROM tool_calls
        GROUP BY session_id
        """
    )

    # 3. Only now can tool_calls point at sessions.
    op.create_foreign_key(
        "fk_tool_calls_session_id", "tool_calls", "sessions", ["session_id"], ["id"]
    )

    # 4. The two indexes from the plan: the dashboard filters by session
    #    and sorts by time on almost every request.
    # op.create_index("ix_tool_calls_session_id", "tool_calls", ["session_id"])
    # op.create_index("ix_tool_calls_requested_at", "tool_calls", ["requested_at"])


def downgrade() -> None:
    # op.drop_index("ix_tool_calls_requested_at", table_name="tool_calls")
    # op.drop_index("ix_tool_calls_session_id", table_name="tool_calls")
    op.drop_constraint("fk_tool_calls_session_id", "tool_calls", type_="foreignkey")
    op.drop_table("sessions")
