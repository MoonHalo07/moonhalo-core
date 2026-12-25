"""W2 MQTT 适配器测试（注入 fake client，不连真实 broker）。"""

import json
from types import SimpleNamespace

import pytest

from app.adapters.base import DeviceOfflineError
from app.adapters.mqtt import MqttAdapter


class FakeMqttClient:
    def __init__(self):
        self.published = []  # (topic, payload)
        self.subscriptions = []
        self.on_connect = None
        self.on_message = None

    def connect(self, host, port, keepalive=60):
        self.host, self.port = host, port

    def loop_start(self):
        pass

    def subscribe(self, topic, qos=1):
        self.subscriptions.append(topic)

    def publish(self, topic, payload, qos=1):
        self.published.append((topic, payload))


def make_device(device_id="mqtt_1", topic_prefix="smarthome/mqtt_1", device_type="light"):
    return SimpleNamespace(
        id=device_id,
        device_type=device_type,
        adapter_config={"topic_prefix": topic_prefix},
    )


@pytest.fixture()
def adapter():
    fake = FakeMqttClient()
    return MqttAdapter(client_factory=lambda: fake), fake


def test_execute_publishes_command(adapter):
    mqtt, fake = adapter
    device = make_device()
    result = mqtt.execute(device, "turn_on", {})
    assert result.success
    assert len(fake.published) == 1
    topic, payload = fake.published[0]
    assert topic == "smarthome/mqtt_1/set"
    assert json.loads(payload) == {"action": "turn_on", "params": {}}


def test_get_state_without_state_raises_offline(adapter):
    mqtt, fake = adapter
    device = make_device()
    with pytest.raises(DeviceOfflineError):
        mqtt.get_state(device)


def test_get_state_after_message(adapter):
    mqtt, fake = adapter
    device = make_device()
    # 先触发订阅（execute 或 get_state 都会 ensure_connected）
    mqtt.execute(device, "turn_on", {})
    # 模拟收到状态消息
    msg = SimpleNamespace(topic="smarthome/mqtt_1/state", payload=b'{"power": "on", "brightness": 80}')
    fake.on_message(fake, None, msg)
    state = mqtt.get_state(device)
    assert state == {"power": "on", "brightness": 80}


def test_missing_topic_prefix_raises(adapter):
    mqtt, fake = adapter
    device = SimpleNamespace(id="x", device_type="light", adapter_config={})
    with pytest.raises(DeviceOfflineError):
        mqtt.execute(device, "turn_on", {})


def test_capabilities_complete(adapter):
    mqtt, fake = adapter
    caps = mqtt.capabilities("ac")
    assert caps
    for cap in caps:
        assert cap["risk_level"] in {"L0", "L1", "L2", "L3"}
