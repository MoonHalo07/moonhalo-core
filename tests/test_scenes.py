"""v0.4 四大场景编排测试。"""

from datetime import datetime

from conftest import bind_device, register_and_headers

from app.services import scene_service


def _bind(env, headers, device_type, name=None):
    resp = bind_device(env.client, headers, device_type=device_type, name=name)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["device_id"]


def _create(env, headers, payload):
    return env.client.post("/api/v1/scenes", json=payload, headers=headers)


def test_scene_create_with_steps(env, alice):
    ac = _bind(env, alice, "ac")
    light = _bind(env, alice, "light")
    resp = _create(
        env,
        alice,
        {
            "name": "回家",
            "scene_type": "home",
            "steps": [
                {"device_id": light, "action": "turn_on", "params": {}, "sort_order": 0},
                {"device_id": ac, "action": "turn_on", "params": {}, "sort_order": 1},
            ],
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["name"] == "回家"
    assert data["scene_type"] == "home"
    assert len(data["steps"]) == 2


def test_scene_auto_fill_template(env, alice):
    # 绑定 light 和 curtain，morning 模板应自动填充 turn_on + open
    light = _bind(env, alice, "light")
    curtain = _bind(env, alice, "curtain")
    resp = _create(env, alice, {"name": "起床", "scene_type": "morning"})
    assert resp.status_code == 200, resp.text
    steps = resp.json()["data"]["steps"]
    assert len(steps) == 2
    by_device = {s["device_id"]: s["action"] for s in steps}
    assert by_device[light] == "turn_on"
    assert by_device[curtain] == "open"


def test_scene_run_low_risk(env, alice):
    light = _bind(env, alice, "light")
    sid = _create(
        env,
        alice,
        {"name": "回家", "steps": [{"device_id": light, "action": "turn_on", "params": {}}]},
    ).json()["data"]["id"]

    r = env.client.post(f"/api/v1/scenes/{sid}/run", headers=alice)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert len(data["executed"]) == 1
    assert data["executed"][0]["action"] == "turn_on"
    assert data["pending_confirmation"] == []
    assert data["failed"] == []

    # 灯已打开
    state = env.client.get(f"/api/v1/devices/{light}/state", headers=alice).json()["data"]
    assert state["state"]["power"] == "on"


def test_scene_run_high_risk_requires_confirmation(env, alice):
    env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "curtain", "action": "open", "risk_level": "L3"},
        headers=alice,
    )
    curtain = _bind(env, alice, "curtain")
    sid = _create(
        env,
        alice,
        {"name": "通风", "steps": [{"device_id": curtain, "action": "open", "params": {}}]},
    ).json()["data"]["id"]

    r = env.client.post(f"/api/v1/scenes/{sid}/run", headers=alice)
    data = r.json()["data"]
    assert data["executed"] == []
    assert len(data["pending_confirmation"]) == 1

    # 待确认列表可查到
    lst = env.client.get("/api/v1/actions?status=requested", headers=alice).json()["data"]
    assert len(lst) == 1


def test_scene_update_and_delete(env, alice):
    light = _bind(env, alice, "light")
    sid = _create(
        env,
        alice,
        {"name": "旧名", "steps": [{"device_id": light, "action": "turn_on", "params": {}}]},
    ).json()["data"]["id"]

    u = env.client.put(f"/api/v1/scenes/{sid}", json={"name": "新名", "enabled": False}, headers=alice)
    assert u.status_code == 200, u.text
    data = u.json()["data"]
    assert data["name"] == "新名"
    assert data["enabled"] is False

    d = env.client.delete(f"/api/v1/scenes/{sid}", headers=alice)
    assert d.status_code == 200
    assert d.json()["data"]["deleted"] == sid

    g = env.client.get(f"/api/v1/scenes/{sid}", headers=alice)
    assert g.status_code == 404


def test_scene_cross_home_forbidden(env, alice):
    light = _bind(env, alice, "light")
    sid = _create(
        env,
        alice,
        {"name": "回家", "steps": [{"device_id": light, "action": "turn_on", "params": {}}]},
    ).json()["data"]["id"]

    bob = register_and_headers(env.client, "bob")
    r = env.client.post(f"/api/v1/scenes/{sid}/run", headers=bob)
    assert r.status_code == 404


def test_scene_schedule_requires_time(env, alice):
    resp = _create(env, alice, {"name": "定时", "trigger": "schedule"})
    assert resp.status_code == 422
    assert resp.json()["code"] == "E1005"


def test_scene_invalid_step_device(env, alice):
    resp = _create(
        env,
        alice,
        {"name": "坏场景", "steps": [{"device_id": "ac_nonexistent", "action": "turn_on", "params": {}}]},
    )
    assert resp.status_code == 404
    assert resp.json()["code"] == "E1003"


def test_get_due_scenes(env, alice):
    _bind(env, alice, "light")
    _create(
        env,
        alice,
        {"name": "定时起床", "trigger": "schedule", "schedule_time": "07:30"},
    )
    _create(
        env,
        alice,
        {"name": "手动场景", "trigger": "manual"},
    )

    db = env.Session()
    due = scene_service.get_due_scenes(db, datetime(2026, 12, 25, 7, 30, 0))
    assert len(due) == 1
    assert due[0]["name"] == "定时起床"

    not_due = scene_service.get_due_scenes(db, datetime(2026, 12, 25, 8, 0, 0))
    assert not_due == []
    db.close()
