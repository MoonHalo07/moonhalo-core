"""W2 Home Assistant 适配器测试（注入 fake httpx client，不连真实 HA）。"""

from types import SimpleNamespace

import pytest

from app.adapters.base import DeviceOfflineError
from app.adapters.ha import HomeAssistantAdapter


class FakeResponse:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


class FakeHttpxClient:
    def __init__(self):
        self.gets = []
        self.posts = []

    def get(self, url, timeout=None):
        self.gets.append(url)
        return FakeResponse(200, {
            "entity_id": "climate.living_room",
            "state": "cool",
            "attributes": {"temperature": 25, "hvac_mode": "cool"},
        })

    def post(self, url, json=None, timeout=None):
        self.posts.append((url, json))
        return FakeResponse(200)


def make_device(device_type="ac"):
    return SimpleNamespace(
        id="ha_1",
        device_type=device_type,
        adapter_config={
            "entity_id": "climate.living_room",
            "base_url": "http://ha:8123",
            "token": "fake-token",
        },
    )


@pytest.fixture()
def adapter():
    fake = FakeHttpxClient()
    return HomeAssistantAdapter(client=fake), fake


def test_get_state_maps_ac(adapter):
    ha, fake = adapter
    state = ha.get_state(make_device())
    assert state == {"power": "on", "temperature": 25, "mode": "cool"}
    assert fake.gets == ["http://ha:8123/api/states/climate.living_room"]


def test_execute_maps_action(adapter):
    ha, fake = adapter
    result = ha.execute(make_device(), "set_temperature", {"temperature": 26})
    assert result.success
    url, body = fake.posts[0]
    assert url == "http://ha:8123/api/services/climate/set_temperature"
    assert body == {"entity_id": "climate.living_room", "temperature": 26}


def test_unsupported_action(adapter):
    ha, fake = adapter
    result = ha.execute(make_device(), "no_such_action", {})
    assert not result.success
    assert result.reason == "unsupported_action"


def test_missing_entity_raises(adapter):
    ha, fake = adapter
    device = SimpleNamespace(id="x", device_type="ac", adapter_config={"base_url": "http://ha:8123"})
    with pytest.raises(DeviceOfflineError):
        ha.get_state(device)


def test_capabilities_complete(adapter):
    ha, fake = adapter
    caps = ha.capabilities("vacuum")
    assert caps
    for cap in caps:
        assert cap["risk_level"] in {"L0", "L1", "L2", "L3"}
