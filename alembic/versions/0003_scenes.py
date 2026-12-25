"""add scenes, scene_steps

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-25
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scenes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("home_id", sa.Integer(), sa.ForeignKey("homes.id"), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("scene_type", sa.String(16), nullable=False, server_default="custom"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("trigger", sa.String(16), nullable=False, server_default="manual"),
        sa.Column("schedule_time", sa.String(5), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_scenes_home_id", "scenes", ["home_id"])

    op.create_table(
        "scene_steps",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "scene_id",
            sa.Integer(),
            sa.ForeignKey("scenes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("device_id", sa.String(32), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column(
            "params",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_scene_steps_scene_id", "scene_steps", ["scene_id"])


def downgrade() -> None:
    op.drop_index("ix_scene_steps_scene_id", table_name="scene_steps")
    op.drop_table("scene_steps")
    op.drop_index("ix_scenes_home_id", table_name="scenes")
    op.drop_table("scenes")
