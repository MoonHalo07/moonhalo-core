"""add home_preferences, risk_overrides, action_logs

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-25
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "home_preferences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("home_id", sa.Integer(), sa.ForeignKey("homes.id"), nullable=False),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column(
            "value",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("home_id", "key", name="uq_preference_home_key"),
    )
    op.create_index("ix_preferences_home_id", "home_preferences", ["home_id"])

    op.create_table(
        "risk_overrides",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("home_id", sa.Integer(), sa.ForeignKey("homes.id"), nullable=False),
        sa.Column("device_id", sa.String(32), nullable=False, server_default=""),
        sa.Column("device_type", sa.String(16), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("risk_level", sa.String(2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "home_id", "device_id", "device_type", "action", name="uq_risk_override"
        ),
    )
    op.create_index("ix_risk_overrides_home_id", "risk_overrides", ["home_id"])

    op.create_table(
        "action_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("home_id", sa.Integer(), sa.ForeignKey("homes.id"), nullable=False),
        sa.Column("device_id", sa.String(32), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column(
            "params",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("risk_level", sa.String(2), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="requested"),
        sa.Column("requested_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("confirmed_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("fail_reason", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_action_logs_home_id", "action_logs", ["home_id"])
    op.create_index("ix_action_logs_device_id", "action_logs", ["device_id"])


def downgrade() -> None:
    op.drop_index("ix_action_logs_device_id", table_name="action_logs")
    op.drop_index("ix_action_logs_home_id", table_name="action_logs")
    op.drop_table("action_logs")
    op.drop_index("ix_risk_overrides_home_id", table_name="risk_overrides")
    op.drop_table("risk_overrides")
    op.drop_index("ix_preferences_home_id", table_name="home_preferences")
    op.drop_table("home_preferences")
