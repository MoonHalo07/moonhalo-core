"""适配器注册表：按 protocol 路由。新增适配器时只需在此注册，不改核心代码。"""

from app.adapters.base import DeviceAdapter
from app.adapters.ha import HomeAssistantAdapter
from app.adapters.mock import MockAdapter
from app.adapters.mqtt import MqttAdapter
from app.core.errors import E1005, err


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, DeviceAdapter] = {}

    def register(self, adapter: DeviceAdapter) -> None:
        self._adapters[adapter.protocol] = adapter

    def get(self, protocol: str) -> DeviceAdapter:
        adapter = self._adapters.get(protocol)
        if adapter is None:
            raise err(
                E1005,
                f"unsupported protocol: {protocol}",
                {"supported": sorted(self._adapters)},
            )
        return adapter

    def supported(self) -> list[str]:
        return sorted(self._adapters)


registry = AdapterRegistry()
registry.register(MockAdapter())
registry.register(MqttAdapter())
registry.register(HomeAssistantAdapter())
