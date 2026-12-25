"""v0.3 自然语言命令解析测试。"""

from conftest import bind_device, register_and_headers

from app.services import command_service
from app.services.llm import ToolCall


class FakeLLM:
    def __init__(self, call):
        self._call = call

    def complete_with_tools(self, system, user, tools):
        return self._call


def _bind_ac(env, headers, name="客厅空调", **kw):
    resp = bind_device(env.client, headers, device_type="ac", name=name, **kw)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["device_id"]


def _patch_llm(monkeypatch, call):
    monkeypatch.setattr(command_service, "LLMClient", lambda: FakeLLM(call))


def test_command_parse_success(env, alice, monkeypatch):
    dev_id = _bind_ac(env, alice)
    call = ToolCall(
        "control_device",
        {"device_id": dev_id, "action": "set_temperature", "params": {"temperature": 26}},
    )
    _patch_llm(monkeypatch, call)

    resp = env.client.post("/api/v1/command", json={"text": "把客厅空调开到 26 度"}, headers=alice)
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["parsed"] is True
    intent = data["intent"]
    assert intent["device_id"] == dev_id
    assert intent["action"] == "set_temperature"
    assert intent["params"] == {"temperature": 26}
    assert intent["risk_level"] == "L1"
    assert intent["requires_confirmation"] is False


def test_command_high_risk_requires_confirmation(env, alice, monkeypatch):
    r = env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "curtain", "action": "open", "risk_level": "L3"},
        headers=alice,
    )
    assert r.status_code == 200
    dev_id = bind_device(
        env.client, alice, device_type="curtain", name="客厅窗帘"
    ).json()["data"]["device_id"]

    call = ToolCall("control_device", {"device_id": dev_id, "action": "open", "params": {}})
    _patch_llm(monkeypatch, call)

    resp = env.client.post("/api/v1/command", json={"text": "打开窗帘"}, headers=alice)
    data = resp.json()["data"]
    assert data["parsed"] is True
    assert data["intent"]["risk_level"] == "L3"
    assert data["intent"]["requires_confirmation"] is True


def test_command_invalid_device(env, alice, monkeypatch):
    _bind_ac(env, alice)
    call = ToolCall(
        "control_device", {"device_id": "ac_nonexistent", "action": "turn_on", "params": {}}
    )
    _patch_llm(monkeypatch, call)
    resp = env.client.post("/api/v1/command", json={"text": "开空调"}, headers=alice)
    data = resp.json()["data"]
    assert data["parsed"] is False
    assert data["reason"] == "invalid_device"


def test_command_cross_home_device(env, alice, monkeypatch):
    dev_id = _bind_ac(env, alice)
    bob = register_and_headers(env.client, "bob")
    _bind_ac(env, bob)  # bob 也有自己的设备，才会走到设备归属校验
    call = ToolCall("control_device", {"device_id": dev_id, "action": "turn_on", "params": {}})
    _patch_llm(monkeypatch, call)
    resp = env.client.post("/api/v1/command", json={"text": "开空调"}, headers=bob)
    data = resp.json()["data"]
    assert data["parsed"] is False
    assert data["reason"] == "invalid_device"


def test_command_unsupported_action(env, alice, monkeypatch):
    dev_id = _bind_ac(env, alice)
    call = ToolCall(
        "control_device", {"device_id": dev_id, "action": "set_brightness", "params": {}}
    )
    _patch_llm(monkeypatch, call)
    resp = env.client.post("/api/v1/command", json={"text": "调亮"}, headers=alice)
    data = resp.json()["data"]
    assert data["parsed"] is False
    assert "unsupported_action" in data["reason"]


def test_command_invalid_params(env, alice, monkeypatch):
    dev_id = _bind_ac(env, alice)
    call = ToolCall(
        "control_device",
        {"device_id": dev_id, "action": "set_temperature", "params": {"temperature": 99}},
    )
    _patch_llm(monkeypatch, call)
    resp = env.client.post("/api/v1/command", json={"text": "调到 99 度"}, headers=alice)
    data = resp.json()["data"]
    assert data["parsed"] is False
    assert "invalid_params" in data["reason"]


def test_command_model_not_configured(env, alice):
    _bind_ac(env, alice)
    # 不注入 fake，模型未配置 → parsed=False
    resp = env.client.post("/api/v1/command", json={"text": "开空调"}, headers=alice)
    data = resp.json()["data"]
    assert data["parsed"] is False
    assert data["reason"] == "model_not_configured_or_no_call"


def test_command_no_devices(env, alice):
    resp = env.client.post("/api/v1/command", json={"text": "开空调"}, headers=alice)
    data = resp.json()["data"]
    assert data["parsed"] is False
    assert data["reason"] == "no_devices"
