"""livekit call sessions table

Revision ID: 0013
Revises: 0012
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "call_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("room_name", sa.String(120), nullable=False),
        sa.Column("caller_name", sa.String(120), nullable=True),
        sa.Column("caller_phone", sa.String(40), nullable=True),
        sa.Column("caller_page_url", sa.String(500), nullable=True),
        sa.Column("caller_orders_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(24), server_default="ringing", nullable=False),
        sa.Column("answered_by", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_sec", sa.Integer(), server_default="0", nullable=False),
    )
    op.create_index("ix_call_sessions_tenant_id", "call_sessions", ["tenant_id"])
    op.create_index("ix_call_sessions_room_name", "call_sessions", ["room_name"], unique=True)
    op.create_index("ix_call_sessions_status", "call_sessions", ["status"])


def downgrade() -> None:
    op.drop_index("ix_call_sessions_status", table_name="call_sessions")
    op.drop_index("ix_call_sessions_room_name", table_name="call_sessions")
    op.drop_index("ix_call_sessions_tenant_id", table_name="call_sessions")
    op.drop_table("call_sessions")
