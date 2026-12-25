from typing import Any, Literal

from pydantic import BaseModel, Field

SceneType = Literal["morning", "away", "home", "sleep", "custom"]
Trigger = Literal["manual", "schedule"]


class SceneStepIn(BaseModel):
    """场景步骤（创建 / 更新场景时提交）。"""

    device_id: str = Field(min_length=1, max_length=32, description="设备 ID")
    action: str = Field(min_length=1, max_length=32, description="动作名，如 turn_on / open")
    params: dict[str, Any] = Field(default_factory=dict, description="动作参数")
    sort_order: int = Field(default=0, description="执行顺序，小的先执行")


class SceneCreateRequest(BaseModel):
    """创建场景请求体。"""

    name: str = Field(min_length=1, max_length=64, description="场景名，如“回家”")
    scene_type: SceneType = Field(default="custom", description="场景类型")
    trigger: Trigger = Field(default="manual", description="触发方式：manual 手动 / schedule 定时")
    schedule_time: str | None = Field(
        default=None,
        pattern=r"^([01]\d|2[0-3]):[0-5]\d$",
        description="定时触发时间（trigger=schedule 时必填），格式 HH:MM",
    )
    steps: list[SceneStepIn] = Field(default_factory=list, description="场景步骤列表")


class SceneUpdateRequest(BaseModel):
    """更新场景请求体（仅更新提供的字段）。"""

    name: str | None = Field(default=None, min_length=1, max_length=64)
    scene_type: SceneType | None = Field(default=None)
    enabled: bool | None = Field(default=None)
    trigger: Trigger | None = Field(default=None)
    schedule_time: str | None = Field(
        default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$"
    )
    steps: list[SceneStepIn] | None = Field(default=None, description="替换全部步骤")
