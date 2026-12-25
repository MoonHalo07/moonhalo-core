from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.device import JsonType


class ActionLog(Base):
    """操作日志：每一笔动作请求全程留痕（谁发起、谁确认、最终结果）。

    状态机：requested → approved / denied / expired / cancelled → executed / failed
    """

    __tablename__ = "action_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    home_id: Mapped[int] = mapped_column(ForeignKey("homes.id"), nullable=False, index=True)
    device_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    risk_level: Mapped[str] = mapped_column(String(2), nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)  # user / ai / scene / rollback
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="requested")
    requested_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    fail_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(nullable=True)

    # 回滚相关
    state_before: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    rollback_action: Mapped[str | None] = mapped_column(String(32), nullable=True)
    rollback_params: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    rolled_back: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rolled_back_at: Mapped[datetime | None] = mapped_column(nullable=True)
