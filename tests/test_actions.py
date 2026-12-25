"""v0.3 风险确认流与操作日志测试。"""

from conftest import bind_device, register_and_headers, set_role


def _bind(env, headers, device_type, name=None):
    resp = bind_device(env.client, headers, device_type=device_type, name=name)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["device_id"]


def _override(env, headers, device_type, action, level):
    return env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": device_type, "action": action, "risk_level": level},
        headers=headers,
    )


def _create(env, headers, device_id, action, source="user", params=None):
    return env.client.post(
        "/api/v1/actions",
        json={"device_id": device_id, "action": action, "params": params or {}, "source": source},
        headers=headers,
    )


def test_action_low_risk_direct_execute(env, alice):
    dev_id = _bind(env, alice, "ac")
    resp = _create(env, alice, dev_id, "turn_on")
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["status"] == "executed"
    assert data["state"]["power"] == "on"

    # 日志可查
    lst = env.client.get("/api/v1/actions", headers=alice).json()["data"]
    assert len(lst) == 1
    assert lst[0]["status"] == "executed"
    assert lst[0]["action"] == "turn_on"
    assert lst[0]["risk_level"] == "L0"


def test_action_high_risk_requires_confirmation(env, alice):
    _override(env, alice, "curtain", "open", "L3")
    dev_id = _bind(env, alice, "curtain")
    resp = _create(env, alice, dev_id, "open", source="ai")
    data = resp.json()["data"]
    assert data["status"] == "requested"
    assert data["requires_confirmation"] is True

    # 待确认列表可查到
    lst = env.client.get("/api/v1/actions?status=requested", headers=alice).json()["data"]
    assert len(lst) == 1
    assert lst[0]["status"] == "requested"


def test_action_confirm_executes(env, alice):
    _override(env, alice, "curtain", "open", "L3")
    dev_id = _bind(env, alice, "curtain")
    action_id = _create(env, alice, dev_id, "open", source="ai").json()["data"]["action_id"]

    c = env.client.post(f"/api/v1/actions/{action_id}/confirm", headers=alice)
    assert c.status_code == 200, c.text
    assert c.json()["data"]["status"] == "executed"

    # 设备已打开
    state = env.client.get(f"/api/v1/devices/{dev_id}/state", headers=alice).json()["data"]
    assert state["state"]["position"] == 100

    # 日志状态更新为 executed
    lst = env.client.get("/api/v1/actions", headers=alice).json()["data"]
    assert lst[0]["status"] == "executed"


def test_action_deny(env, alice):
    _override(env, alice, "curtain", "open", "L3")
    dev_id = _bind(env, alice, "curtain")
    action_id = _create(env, alice, dev_id, "open", source="ai").json()["data"]["action_id"]

    d = env.client.post(f"/api/v1/actions/{action_id}/deny", headers=alice)
    assert d.json()["data"]["status"] == "denied"

    # 设备未被操作（仍是初始关闭状态）
    state = env.client.get(f"/api/v1/devices/{dev_id}/state", headers=alice).json()["data"]
    assert state["state"]["position"] == 0

    lst = env.client.get("/api/v1/actions", headers=alice).json()["data"]
    assert lst[0]["status"] == "denied"


def test_action_confirm_twice_forbidden(env, alice):
    _override(env, alice, "curtain", "open", "L3")
    dev_id = _bind(env, alice, "curtain")
    action_id = _create(env, alice, dev_id, "open", source="ai").json()["data"]["action_id"]
    env.client.post(f"/api/v1/actions/{action_id}/confirm", headers=alice)

    c2 = env.client.post(f"/api/v1/actions/{action_id}/confirm", headers=alice)
    assert c2.status_code == 409
    assert c2.json()["code"] == "E1008"


def test_action_cross_home(env, alice):
    _override(env, alice, "curtain", "open", "L3")
    dev_id = _bind(env, alice, "curtain")
    action_id = _create(env, alice, dev_id, "open", source="ai").json()["data"]["action_id"]

    bob = register_and_headers(env.client, "bob")
    c = env.client.post(f"/api/v1/actions/{action_id}/confirm", headers=bob)
    assert c.status_code == 404
    assert c.json()["code"] == "E1003"


def test_action_invalid_action(env, alice):
    dev_id = _bind(env, alice, "ac")
    resp = _create(env, alice, dev_id, "set_brightness")
    assert resp.status_code == 422
    assert resp.json()["code"] == "E1005"


def test_action_guest_forbidden(env, alice):
    dev_id = _bind(env, alice, "ac")
    bob = register_and_headers(env.client, "bob")
    set_role(env, "bob", "guest")
    r = _create(env, bob, dev_id, "turn_on")
    assert r.status_code == 403
    assert r.json()["code"] == "E1007"
