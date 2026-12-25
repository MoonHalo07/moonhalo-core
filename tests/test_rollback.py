"""v0.5 动作回滚测试。"""

from conftest import bind_device, register_and_headers


def _bind(env, headers, device_type, name=None):
    resp = bind_device(env.client, headers, device_type=device_type, name=name)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["device_id"]


def _create(env, headers, device_id, action, params=None, source="user"):
    return env.client.post(
        "/api/v1/actions",
        json={"device_id": device_id, "action": action, "params": params or {}, "source": source},
        headers=headers,
    )


def _rollback(env, headers, action_id):
    return env.client.post(f"/api/v1/actions/{action_id}/rollback", headers=headers)


def test_rollback_turn_on(env, alice):
    light = _bind(env, alice, "light")
    aid = _create(env, alice, light, "turn_on").json()["data"]["action_id"]

    state = env.client.get(f"/api/v1/devices/{light}/state", headers=alice).json()["data"]
    assert state["state"]["power"] == "on"

    r = _rollback(env, alice, aid)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["status"] == "rolled_back"
    assert r.json()["data"]["rollback_action"] == "turn_off"

    state = env.client.get(f"/api/v1/devices/{light}/state", headers=alice).json()["data"]
    assert state["state"]["power"] == "off"

    # 原日志标记已回滚
    lst = env.client.get("/api/v1/actions", headers=alice).json()["data"]
    original = [a for a in lst if a["id"] == aid][0]
    assert original["rolled_back"] is True


def test_rollback_set_temperature_restores_previous(env, alice):
    ac = _bind(env, alice, "ac")
    # 默认温度 26，先改到 22 再回滚应恢复 26
    aid = _create(env, alice, ac, "set_temperature", {"temperature": 22}).json()["data"]["action_id"]

    state = env.client.get(f"/api/v1/devices/{ac}/state", headers=alice).json()["data"]
    assert state["state"]["temperature"] == 22

    r = _rollback(env, alice, aid)
    assert r.status_code == 200, r.text

    state = env.client.get(f"/api/v1/devices/{ac}/state", headers=alice).json()["data"]
    assert state["state"]["temperature"] == 26


def test_rollback_twice_forbidden(env, alice):
    light = _bind(env, alice, "light")
    aid = _create(env, alice, light, "turn_on").json()["data"]["action_id"]
    _rollback(env, alice, aid)

    r2 = _rollback(env, alice, aid)
    assert r2.status_code == 409
    assert r2.json()["code"] == "E1008"


def test_rollback_not_reversible(env, alice):
    vacuum = _bind(env, alice, "vacuum")
    # return_to_dock 是单向动作，不可回滚；先执行它本身
    aid = _create(env, alice, vacuum, "return_to_dock").json()["data"]["action_id"]

    r = _rollback(env, alice, aid)
    assert r.status_code == 422
    assert r.json()["code"] == "E1005"


def test_rollback_pending_not_allowed(env, alice):
    env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "curtain", "action": "open", "risk_level": "L3"},
        headers=alice,
    )
    curtain = _bind(env, alice, "curtain")
    aid = _create(env, alice, curtain, "open", source="ai").json()["data"]["action_id"]

    # 待确认动作尚未执行，不能回滚
    r = _rollback(env, alice, aid)
    assert r.status_code == 409
    assert r.json()["code"] == "E1008"


def test_rollback_cross_home(env, alice):
    light = _bind(env, alice, "light")
    aid = _create(env, alice, light, "turn_on").json()["data"]["action_id"]

    bob = register_and_headers(env.client, "bob")
    r = _rollback(env, bob, aid)
    assert r.status_code == 404
