from datetime import datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

JsonType = JSON().with_variant(JSONB(), "postgresql")


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)  # 服务端生成，如 ac_a1b2c3d4
    home_id: Mapped[int] = mapped_column(ForeignKey("homes.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    device_type: Mapped[str] = mapped_column(String(16), nullable=False)
    protocol: Mapped[str] = mapped_column(String(16), nullable=False)
    adapter_config: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    online: Mapped[bool] = mapped_column(nullable=False, default=True)
    needs_attention: Mapped[bool] = mapped_column(nullable=False, default=False)
    state_cache: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
