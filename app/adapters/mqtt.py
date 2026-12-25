"""MQTT 适配器：通过 MQTT 主题与设备/网关通信（同步接口，后台线程收发）。

adapter_config 配置示例：
{
  "topic_prefix": "smarthome/dev_1",   # 设备主题前缀（必填）
  "broker_host": "localhost",          # 可选，默认取全局配置 MQTT_HOST
  "broker_port": 1883,                 # 可选
  "command_topic": "set",              # 命令主题后缀，默认 "set"
  "state_topic": "state"               # 状态主题后缀，默认 "state"
}

行为：
  - execute：向 {prefix}/set 发布 {"action":..., "params":...}
  - get_state：返回最近一次从 {prefix}/state 收到的状态；未收到则抛 DeviceOfflineError
"""

import json
import threading
from typing import Any, Callable, ClassVar

from app.adapters.base import DeviceAdapter, DeviceOfflineError, ExecResult
from app.config import get_settings
from app.services.capability_defaults import DEFAULT_CAPABILITIES


class MqttAdapter(DeviceAdapter):
    protocol: ClassVar[str] = "mqtt"

    def __init__(self, client_factory: Callable[[], Any] | None = None) -> None:
        # client_factory 用于测试注入 fake；生产环境默认创建 paho-mqtt 客户端
        self._client_factory = client_factory or self._make_client
        self._client = None
        self._lock = threading.Lock()
        self._states: dict[str, dict[str, Any]] = {}
        self._subscribed: set[str] = set()

    # ----- 接口实现 -----

    def get_state(self, device) -> dict[str, Any]:
        self._ensure_connected(device)
        state = self._states.get(device.id)
        if state is None:
            raise DeviceOfflineError(f"mqtt device {device.id} has no state yet")
        return dict(state)

    def execute(self, device, action: str, params: dict[str, Any]) -> ExecResult:
        self._ensure_connected(device)
        topic = self._topic(device, "command_topic", "set")
        payload = json.dumps({"action": action, "params": params or {}})
        try:
            self._client.publish(topic, payload, qos=1)
        except Exception as exc:  # noqa: BLE001
            return ExecResult(False, f"mqtt_publish_failed:{exc}")
        return ExecResult(True)

    def capabilities(self, device_type: str) -> list[dict[str, Any]]:
        caps = DEFAULT_CAPABILITIES.get(device_type)
        if caps is None:
            raise ValueError(f"unknown device_type: {device_type}")
        return [{"action": a, "params_schema": s, "risk_level": r} for a, s, r in caps]

    # ----- 内部 -----

    def _make_client(self):
        import paho.mqtt.client as mqtt

        settings = get_settings()
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        host = settings.mqtt_host
        port = settings.mqtt_port
        client.connect(host, port, keepalive=60)
        client.loop_start()
        return client

    def _ensure_connected(self, device) -> None:
        with self._lock:
            if self._client is None:
                self._client = self._client_factory()
                # 统一设置回调（真实 paho client 与测试 fake 均生效）
                self._client.on_connect = self._on_connect
                self._client.on_message = self._on_message
        self._ensure_subscribed(device)

    def _ensure_subscribed(self, device) -> None:
        state_topic = self._topic(device, "state_topic", "state")
        if state_topic in self._subscribed:
            return
        try:
            self._client.subscribe(state_topic, qos=1)
            self._subscribed.add(state_topic)
        except Exception:  # noqa: BLE001
            pass

    def _topic(self, device, key: str, default: str) -> str:
        cfg = device.adapter_config or {}
        prefix = cfg.get("topic_prefix")
        if not prefix:
            raise DeviceOfflineError(f"mqtt device {device.id} missing topic_prefix")
        suffix = cfg.get(key, default)
        return f"{prefix}/{suffix}"

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):  # noqa: D401
        # 重连后需重新订阅已有主题
        for topic in list(self._subscribed):
            client.subscribe(topic, qos=1)

    def _on_message(self, client, userdata, msg):  # noqa: D401
        try:
            data = json.loads(msg.payload.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return
        # 从 {prefix}/state 反推 device_id：prefix 是倒数第二个分段
        parts = msg.topic.rstrip("/").split("/")
        if len(parts) >= 2 and parts[-1] == "state":
            device_id = parts[-2]
            self._states[device_id] = data
