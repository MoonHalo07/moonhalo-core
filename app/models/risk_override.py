from datetime import datetime

from sqlalchemy import ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class RiskOverride(Base):
    """用户自定义危险等级覆盖。

    device_id 为空串 "" 时表示「按设备类型整类覆盖」，
    否则表示「仅覆盖单个设备」。最终生效等级 = 设备级覆盖 > 类型级覆盖 > 服务端默认。
    """

    __tablename__ = "risk_overrides"
    __table_args__ = (
        UniqueConstraint(
            "home_id", "device_id", "device_type", "action", name="uq_risk_override"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    home_id: Mapped[int] = mapped_column(ForeignKey("homes.id"), nullable=False, index=True)
    device_id: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    device_type: Mapped[str] = mapped_column(String(16), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(2), nullable=False)  # L0 / L1 / L2 / L3
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
