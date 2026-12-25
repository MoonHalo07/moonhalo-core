"""init: users, homes, home_members, devices, device_capabilities

Revision ID: 0001
Revises:
Create Date: 2026-12-25
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "homes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "home_members",
        sa.Column("home_id", sa.Integer(), sa.ForeignKey("homes.id"), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("role", sa.String(16), nullable=False),
    )

    op.create_table(
        "devices",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("home_id", sa.Integer(), sa.ForeignKey("homes.id"), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("device_type", sa.String(16), nullable=False),
        sa.Column("protocol", sa.String(16), nullable=False),
        sa.Column(
            "adapter_config",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("online", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("needs_attention", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("state_cache", postgresql.JSONB(), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_devices_home_id", "devices", ["home_id"])
    op.create_index("ix_devices_home_type", "devices", ["home_id", "device_type"])

    op.create_table(
        "device_capabilities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("device_id", sa.String(32), sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column(
            "params_schema",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("risk_level", sa.String(2), nullable=False),
        sa.UniqueConstraint("device_id", "action", name="uq_capability_device_action"),
    )
    op.create_index("ix_capabilities_device_id", "device_capabilities", ["device_id"])


def downgrade() -> None:
    op.drop_index("ix_capabilities_device_id", table_name="device_capabilities")
    op.drop_table("device_capabilities")
    op.drop_index("ix_devices_home_type", table_name="devices")
    op.drop_index("ix_devices_home_id", table_name="devices")
    op.drop_table("devices")
    op.drop_table("home_members")
    op.drop_table("homes")
    op.drop_table("users")
