from typing import Any, Literal

from pydantic import BaseModel, Field


class ActionCreateRequest(BaseModel):
    """发起动作请求体。"""

    device_id: str = Field(min_length=1, max_length=32, description="设备 ID")
    action: str = Field(min_length=1, max_length=32, description="动作名，如 turn_on / open")
    params: dict[str, Any] = Field(default_factory=dict, description="动作参数")
    source: Literal["user", "ai", "scene", "rollback"] = Field(
        default="user", description="动作来源：user 手动 / ai 管家 / scene 场景 / rollback 回滚"
    )
