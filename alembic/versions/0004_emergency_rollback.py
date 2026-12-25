"""add emergency_stop to homes; add rollback fields to action_logs

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-25
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "homes",
        sa.Column("emergency_stop", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )

    op.add_column("action_logs", sa.Column("state_before", postgresql.JSONB(), nullable=True))
    op.add_column("action_logs", sa.Column("rollback_action", sa.String(32), nullable=True))
    op.add_column("action_logs", sa.Column("rollback_params", postgresql.JSONB(), nullable=True))
    op.add_column(
        "action_logs",
        sa.Column("rolled_back", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column("action_logs", sa.Column("rolled_back_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("action_logs", "rolled_back_at")
    op.drop_column("action_logs", "rolled_back")
    op.drop_column("action_logs", "rollback_params")
    op.drop_column("action_logs", "rollback_action")
    op.drop_column("action_logs", "state_before")
    op.drop_column("homes", "emergency_stop")
