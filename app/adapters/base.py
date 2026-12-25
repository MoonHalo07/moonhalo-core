"""设备适配器统一接口。核心控制层只面向该接口，新增协议不改核心代码。"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar


class DeviceOfflineError(Exception):
    """设备离线。"""


@dataclass
class ExecResult:
    success: bool
    reason: str = ""


class DeviceAdapter(ABC):
    protocol: ClassVar[str]

    @abstractmethod
    def get_state(self, device) -> dict[str, Any]:
        """实时查询设备状态。设备离线时抛 DeviceOfflineError。"""

    @abstractmethod
    def execute(self, device, action: str, params: dict[str, Any]) -> ExecResult:
        """执行设备动作（W2 接入控制链路，W1 仅供测试与 Mock 验证）。"""

    @abstractmethod
    def capabilities(self, device_type: str) -> list[dict[str, Any]]:
        """返回 [{action, params_schema, risk_level}, ...]"""

    def health_check(self, device) -> bool:
        try:
            self.get_state(device)
            return True
        except DeviceOfflineError:
            return False
