from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.device import JsonType


class Scene(Base):
    """场景：一组设备动作的编排（起床 / 离家 / 回家 / 睡眠 / 自定义）。

    触发方式 trigger：
    - manual：手动触发（POST /scenes/{id}/run）
    - schedule：定时触发（schedule_time 到点，由后台调度器执行）
    """

    __tablename__ = "scenes"

    id: Mapped[int] = mapped_column(primary_key=True)
    home_id: Mapped[int] = mapped_column(ForeignKey("homes.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    scene_type: Mapped[str] = mapped_column(String(16), nullable=False, default="custom")
    # morning / away / home / sleep / custom
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    trigger: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")
    # manual / schedule
    schedule_time: Mapped[str | None] = mapped_column(String(5), nullable=True)  # "HH:MM"
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )


class SceneStep(Base):
    """场景步骤：场景内的一条设备动作。"""

    __tablename__ = "scene_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    scene_id: Mapped[int] = mapped_column(
        ForeignKey("scenes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    device_id: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    sort_order: Mapped[int] = mapped_column(nullable=False, default=0)
