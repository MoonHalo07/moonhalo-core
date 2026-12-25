from typing import Any

from pydantic import BaseModel, Field


class PreferenceUpsertRequest(BaseModel):
    """新增 / 覆盖一个用户喜好档案项。"""

    key: str = Field(
        min_length=1,
        max_length=64,
        description="偏好键，如 target_temperature / clean_frequency / sleep_time",
    )
    value: dict[str, Any] = Field(default_factory=dict, description="偏好内容（任意 JSON 对象）")


class RiskOverrideUpsertRequest(BaseModel):
    """新增 / 覆盖一条危险等级规则。"""

    device_type: str = Field(
        min_length=1, max_length=16, description="设备类型：ac / light / curtain / plug / vacuum"
    )
    action: str = Field(min_length=1, max_length=32, description="动作名，如 turn_on / open")
    risk_level: str = Field(
        pattern=r"^L[0-3]$", description="危险等级：L0 低 ~ L3 高；L2 及以上需每次用户确认"
    )
    device_id: str = Field(
        default="",
        max_length=32,
        description="留空=按设备类型整类覆盖；填写=仅覆盖单个设备",
    )
