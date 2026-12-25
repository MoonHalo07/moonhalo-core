"""v0.3 家庭设置（用户喜好档案 + 危险等级覆盖）测试。"""

from conftest import register_and_headers, set_role


def _put_pref(client, headers, key, value):
    return client.put(
        "/api/v1/settings/preferences", json={"key": key, "value": value}, headers=headers
    )


def test_preference_upsert_and_list(env, alice):
    r = _put_pref(env.client, alice, "target_temperature", {"winter": 22, "summer": 24})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["key"] == "target_temperature"

    # 同 key 覆盖更新，不新增
    r2 = _put_pref(env.client, alice, "target_temperature", {"winter": 24})
    assert r2.status_code == 200
    assert r2.json()["data"]["value"] == {"winter": 24}

    lst = env.client.get("/api/v1/settings/preferences", headers=alice)
    data = lst.json()["data"]
    assert len(data) == 1
    assert data[0]["value"] == {"winter": 24}


def test_preference_delete(env, alice):
    _put_pref(env.client, alice, "sleep_time", {"hour": 23})
    r = env.client.delete("/api/v1/settings/preferences/sleep_time", headers=alice)
    assert r.status_code == 200
    assert r.json()["data"]["deleted"] == "sleep_time"

    r2 = env.client.delete("/api/v1/settings/preferences/sleep_time", headers=alice)
    assert r2.status_code == 404
    assert r2.json()["code"] == "E1003"


def test_preference_cross_home_isolation(env, alice):
    _put_pref(env.client, alice, "clean_frequency", {"days": 3})
    bob = register_and_headers(env.client, "bob")
    lst = env.client.get("/api/v1/settings/preferences", headers=bob)
    assert lst.json()["data"] == []


def test_risk_override_type_level(env, alice):
    r = env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "curtain", "action": "open", "risk_level": "L3"},
        headers=alice,
    )
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["risk_level"] == "L3"
    assert data["device_id"] is None

    # 同规则覆盖更新
    r2 = env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "curtain", "action": "open", "risk_level": "L2"},
        headers=alice,
    )
    assert r2.json()["data"]["risk_level"] == "L2"

    lst = env.client.get("/api/v1/settings/risk-overrides", headers=alice)
    assert len(lst.json()["data"]) == 1


def test_risk_override_device_level(env, alice):
    env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "curtain", "action": "open", "risk_level": "L3"},
        headers=alice,
    )
    r = env.client.put(
        "/api/v1/settings/risk-overrides",
        json={
            "device_type": "curtain",
            "action": "open",
            "risk_level": "L1",
            "device_id": "curtain_abc12345",
        },
        headers=alice,
    )
    assert r.status_code == 200
    lst = env.client.get("/api/v1/settings/risk-overrides", headers=alice)
    assert len(lst.json()["data"]) == 2


def test_risk_override_invalid_action(env, alice):
    # ac 设备不支持 set_brightness
    r = env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "ac", "action": "set_brightness", "risk_level": "L2"},
        headers=alice,
    )
    assert r.status_code == 422
    assert r.json()["code"] == "E1005"


def test_risk_override_invalid_type(env, alice):
    r = env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "unknown", "action": "turn_on", "risk_level": "L2"},
        headers=alice,
    )
    assert r.status_code == 422
    assert r.json()["code"] == "E1005"


def test_risk_override_invalid_level(env, alice):
    r = env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "ac", "action": "turn_on", "risk_level": "L9"},
        headers=alice,
    )
    assert r.status_code == 422
    assert r.json()["code"] == "E1005"


def test_risk_override_delete(env, alice):
    r = env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "curtain", "action": "open", "risk_level": "L3"},
        headers=alice,
    )
    oid = r.json()["data"]["id"]
    d = env.client.delete(f"/api/v1/settings/risk-overrides/{oid}", headers=alice)
    assert d.status_code == 200
    assert d.json()["data"]["deleted"] == oid


def test_risk_override_cross_home(env, alice):
    r = env.client.put(
        "/api/v1/settings/risk-overrides",
        json={"device_type": "curtain", "action": "open", "risk_level": "L3"},
        headers=alice,
    )
    oid = r.json()["data"]["id"]
    bob = register_and_headers(env.client, "bob")

    # 越权删除 → 403 E1002
    d = env.client.delete(f"/api/v1/settings/risk-overrides/{oid}", headers=bob)
    assert d.status_code == 403
    assert d.json()["code"] == "E1002"

    # 列表隔离
    lst = env.client.get("/api/v1/settings/risk-overrides", headers=bob)
    assert lst.json()["data"] == []


def test_settings_guest_forbidden(env, alice):
    bob = register_and_headers(env.client, "bob")
    set_role(env, "bob", "guest")
    r = env.client.put(
        "/api/v1/settings/preferences",
        json={"key": "x", "value": {}},
        headers=bob,
    )
    assert r.status_code == 403
    assert r.json()["code"] == "E1007"
