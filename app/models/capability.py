from typing import Any

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.device import JsonType


class DeviceCapability(Base):
    __tablename__ = "device_capabilities"
    __table_args__ = (
        UniqueConstraint("device_id", "action", name="uq_capability_device_action"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("devices.id"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    params_schema: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    risk_level: Mapped[str] = mapped_column(String(2), nullable=False)  # L0/L1/L2/L3，服务端定义
