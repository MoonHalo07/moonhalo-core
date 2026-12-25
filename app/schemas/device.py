from typing import Any, Literal

from pydantic import BaseModel, Field

DeviceType = Literal["ac", "light", "curtain", "plug", "vacuum"]


class DeviceBindRequest(BaseModel):
    """绑定设备请求体。device_id 由服务端生成；risk_level 不允许客户端提交。"""

    name: str = Field(min_length=1, max_length=64, description="设备名称，如“客厅空调”")
    device_type: DeviceType = Field(
        description="设备类型：ac 空调 / light 灯 / curtain 窗帘 / plug 插座 / vacuum 扫地机"
    )
    protocol: str = Field(default="mock", description="接入协议，W1 仅支持 mock（虚拟设备）")
    adapter_config: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "适配器配置。mock 协议支持 fault_injection 故障注入："
            "offline 模拟离线、exec_timeout_actions 模拟执行超时、"
            "fail_actions 模拟执行失败、state_mismatch_actions 模拟状态不一致"
        ),
    )
