"""add visitor_id and direction to call_sessions for admin callback

Revision ID: 0014
Revises: 0013
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("call_sessions", sa.Column("visitor_id", sa.String(64), nullable=True))
    op.add_column(
        "call_sessions",
        sa.Column("direction", sa.String(16), server_default="inbound", nullable=False),
    )
    op.create_index("ix_call_sessions_visitor_id", "call_sessions", ["visitor_id"])


def downgrade() -> None:
    op.drop_index("ix_call_sessions_visitor_id", table_name="call_sessions")
    op.drop_column("call_sessions", "direction")
    op.drop_column("call_sessions", "visitor_id")
