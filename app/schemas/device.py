from typing import Any, Literal

from pydantic import BaseModel, Field

DeviceType = Literal["ac", "light", "curtain", "plug", "vacuum"]


class DeviceBindRequest(BaseModel):
    """绑定设备请求体。device_id 由服务端生成；risk_level 不允许客户端提交。"""

    name: str = Field(min_length=1, max_length=64, description="设备名称，如“客厅空调”")
    device_type: DeviceType = Field(
        description="设备类型：ac 空调 / light 灯 / curtain 窗帘 / plug 插座 / vacuum 扫地机"
    )
    protocol: str = Field(default="mock", description="接入协议：mock 虚拟 / mqtt / ha（Home Assistant）")
    adapter_config: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "适配器配置。mock 协议支持 fault_injection 故障注入："
            "offline 模拟离线、exec_timeout_actions 模拟执行超时、"
            "fail_actions 模拟执行失败、state_mismatch_actions 模拟状态不一致；"
            "mqtt 协议需 topic_prefix（如 smarthome/dev1）；"
            "ha 协议需 entity_id 与 base_url"
        ),
    )


class DeviceControlRequest(BaseModel):
    """手动控制请求体：直接执行设备动作（绕过 AI，走核心控制层）。"""

    action: str = Field(min_length=1, max_length=32, description="动作名，如 turn_on / set_temperature")
    params: dict[str, Any] = Field(
        default_factory=dict, description="动作参数，须符合设备能力声明中的 params_schema"
    )
