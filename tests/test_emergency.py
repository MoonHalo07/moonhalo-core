"""v0.5 紧急停止（一键断流）测试。"""

from conftest import bind_device, register_and_headers, set_role

from app.services import command_service
from app.services.llm import ToolCall


class FakeLLM:
    def __init__(self, call):
        self._call = call

    def complete_with_tools(self, system, user, tools):
        return self._call


def _bind(env, headers, device_type, name=None):
    resp = bind_device(env.client, headers, device_type=device_type, name=name)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["device_id"]


def _patch_llm(monkeypatch, call):
    monkeypatch.setattr(command_service, "LLMClient", lambda: FakeLLM(call))


def _stop(env, headers):
    return env.client.post("/api/v1/emergency/stop", headers=headers)


def _resume(env, headers):
    return env.client.post("/api/v1/emergency/resume", headers=headers)


def test_emergency_stop_blocks_ai_command(env, alice, monkeypatch):
    dev_id = _bind(env, alice, "ac")
    _stop(env, alice)

    call = ToolCall("control_device", {"device_id": dev_id, "action": "turn_on", "params": {}})
    _patch_llm(monkeypatch, call)
    resp = env.client.post("/api/v1/command", json={"text": "开空调"}, headers=alice)
    data = resp.json()["data"]
    assert data["parsed"] is False
    assert data["reason"] == "emergency_stop"


def test_emergency_stop_blocks_ai_action(env, alice):
    dev_id = _bind(env, alice, "ac")
    _stop(env, alice)

    r = env.client.post(
        "/api/v1/actions",
        json={"device_id": dev_id, "action": "turn_on", "params": {}, "source": "ai"},
        headers=alice,
    )
    assert r.status_code == 409
    assert r.json()["code"] == "E1009"


def test_emergency_stop_blocks_scene(env, alice):
    light = _bind(env, alice, "light")
    sid = env.client.post(
        "/api/v1/scenes",
        json={"name": "回家", "steps": [{"device_id": light, "action": "turn_on", "params": {}}]},
        headers=alice,
    ).json()["data"]["id"]

    _stop(env, alice)
    r = env.client.post(f"/api/v1/scenes/{sid}/run", headers=alice)
    assert r.status_code == 409
    assert r.json()["code"] == "E1009"


def test_emergency_stop_cancels_pending(env, alice):
    env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "curtain", "action": "open", "risk_level": "L3"},
        headers=alice,
    )
    curtain = _bind(env, alice, "curtain")
    aid = env.client.post(
        "/api/v1/actions",
        json={"device_id": curtain, "action": "open", "params": {}, "source": "ai"},
        headers=alice,
    ).json()["data"]["action_id"]

    resp = _stop(env, alice)
    assert resp.json()["data"]["cancelled_actions"] == 1

    # 待确认动作已取消，无法再 confirm
    c = env.client.post(f"/api/v1/actions/{aid}/confirm", headers=alice)
    assert c.status_code == 409
    assert c.json()["code"] == "E1008"


def test_emergency_stop_manual_control_still_works(env, alice):
    dev_id = _bind(env, alice, "ac")
    _stop(env, alice)

    # 手动控制（用户自己的手）不受急停影响
    r = env.client.post(
        f"/api/v1/devices/{dev_id}/control",
        json={"action": "turn_on", "params": {}},
        headers=alice,
    )
    assert r.status_code == 200, r.text


def test_emergency_resume(env, alice):
    _stop(env, alice)
    st = env.client.get("/api/v1/emergency/status", headers=alice).json()["data"]
    assert st["emergency_stop"] is True

    _resume(env, alice)
    st = env.client.get("/api/v1/emergency/status", headers=alice).json()["data"]
    assert st["emergency_stop"] is False


def test_emergency_stop_owner_only(env, alice):
    bob = register_and_headers(env.client, "bob")
    set_role(env, "bob", "member")
    r = _stop(env, bob)
    assert r.status_code == 403
    assert r.json()["code"] == "E1007"
