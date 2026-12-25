"""W2 手动控制接口测试。"""

from conftest import bind_device, register_and_headers, set_role


def _bind_ac(env, headers, **kw):
    resp = bind_device(env.client, headers, device_type="ac", **kw)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["device_id"]


def test_control_turn_on_success(env, alice):
    dev_id = _bind_ac(env, alice)
    resp = env.client.post(
        f"/api/v1/devices/{dev_id}/control",
        json={"action": "turn_on", "params": {}},
        headers=alice,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["success"] is True
    assert data["state"]["power"] == "on"


def test_control_set_temperature_success(env, alice):
    dev_id = _bind_ac(env, alice)
    resp = env.client.post(
        f"/api/v1/devices/{dev_id}/control",
        json={"action": "set_temperature", "params": {"temperature": 26}},
        headers=alice,
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["state"]["temperature"] == 26


def test_control_invalid_params(env, alice):
    dev_id = _bind_ac(env, alice)
    # 越界温度
    resp = env.client.post(
        f"/api/v1/devices/{dev_id}/control",
        json={"action": "set_temperature", "params": {"temperature": 99}},
        headers=alice,
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "E1005"
    # 缺失参数
    resp2 = env.client.post(
        f"/api/v1/devices/{dev_id}/control",
        json={"action": "set_temperature", "params": {}},
        headers=alice,
    )
    assert resp2.status_code == 422
    assert resp2.json()["code"] == "E1005"


def test_control_unsupported_action(env, alice):
    dev_id = _bind_ac(env, alice)
    # ac 设备不支持 set_brightness
    resp = env.client.post(
        f"/api/v1/devices/{dev_id}/control",
        json={"action": "set_brightness", "params": {"brightness": 50}},
        headers=alice,
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "E1005"


def test_control_guest_forbidden(env, alice):
    dev_id = _bind_ac(env, alice)
    bob = register_and_headers(env.client, "bob")
    set_role(env, "bob", "guest")
    resp = env.client.post(
        f"/api/v1/devices/{dev_id}/control",
        json={"action": "turn_on", "params": {}},
        headers=bob,
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "E1007"


def test_control_offline_device(env, alice):
    resp = bind_device(
        env.client,
        alice,
        device_type="light",
        adapter_config={"fault_injection": {"offline": True}},
    )
    dev_id = resp.json()["data"]["device_id"]
    r = env.client.post(
        f"/api/v1/devices/{dev_id}/control",
        json={"action": "turn_on", "params": {}},
        headers=alice,
    )
    assert r.status_code == 503
    assert r.json()["code"] == "E1006"


def test_control_execution_failure(env, alice):
    resp = bind_device(
        env.client,
        alice,
        device_type="light",
        adapter_config={"fault_injection": {"fail_actions": ["turn_on"]}},
    )
    dev_id = resp.json()["data"]["device_id"]
    r = env.client.post(
        f"/api/v1/devices/{dev_id}/control",
        json={"action": "turn_on", "params": {}},
        headers=alice,
    )
    assert r.status_code == 500
    assert r.json()["code"] == "E5001"


def test_control_cross_home_forbidden(env, alice):
    dev_id = _bind_ac(env, alice)
    bob = register_and_headers(env.client, "bob")  # bob 在自己的家庭
    r = env.client.post(
        f"/api/v1/devices/{dev_id}/control",
        json={"action": "turn_on", "params": {}},
        headers=bob,
    )
    assert r.status_code == 403
    assert r.json()["code"] == "E1002"
