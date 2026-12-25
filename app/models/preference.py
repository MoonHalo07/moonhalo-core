from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.device import JsonType


class HomePreference(Base):
    """用户喜好档案：存于闸门，供 AI 管家读取分析（key-value 结构）。

    示例：{"key": "target_temperature", "value": {"winter": 22, "summer": 24}}
    """

    __tablename__ = "home_preferences"
    __table_args__ = (UniqueConstraint("home_id", "key", name="uq_preference_home_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    home_id: Mapped[int] = mapped_column(ForeignKey("homes.id"), nullable=False, index=True)
    key: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )
