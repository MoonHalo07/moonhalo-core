import pytest

from app.services.capability_defaults import DEFAULT_CAPABILITIES

from conftest import bind_device, set_role


@pytest.mark.parametrize("device_type", ["ac", "light", "curtain", "plug", "vacuum"])
def test_bind_five_device_types(env, alice, device_type):
    resp = bind_device(env.client, alice, device_type=device_type)
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["device_id"].startswith(f"{device_type}_")
    # 能力由服务端自动初始化，且与默认值一致
    expected = {a for a, _, _ in DEFAULT_CAPABILITIES[device_type]}
    actual = {c["action"] for c in data["capabilities"]}
    assert actual == expected
    for cap in data["capabilities"]:
        assert cap["risk_level"] in {"L0", "L1", "L2", "L3"}


def test_bind_unsupported_protocol(env, alice):
    resp = bind_device(env.client, alice, protocol="mqtt")  # W1 未实现 mqtt
    assert resp.status_code == 422
    assert resp.json()["code"] == "E1005"


def test_bind_ignores_client_supplied_device_id(env, alice):
    resp = env.client.post(
        "/api/v1/devices",
        json={"name": "x", "device_type": "ac", "protocol": "mock",
              "adapter_config": {}, "device_id": "hacked_id"},
        headers=alice,
    )
    assert resp.status_code == 200
    # device_id 只能由服务端生成，客户端提交的一律忽略
    assert resp.json()["data"]["device_id"] != "hacked_id"


def test_list_devices_with_filter(env, alice):
    bind_device(env.client, alice, device_type="ac")
    bind_device(env.client, alice, device_type="light")
    bind_device(env.client, alice, device_type="light")

    resp = env.client.get("/api/v1/devices", headers=alice)
    assert len(resp.json()["data"]) == 3

    resp = env.client.get("/api/v1/devices?device_type=light", headers=alice)
    data = resp.json()["data"]
    assert len(data) == 2
    assert all(d["device_type"] == "light" for d in data)


def test_device_detail(env, alice):
    device_id = bind_device(env.client, alice).json()["data"]["device_id"]
    resp = env.client.get(f"/api/v1/devices/{device_id}", headers=alice)
    assert resp.status_code == 200
    assert resp.json()["data"]["device_id"] == device_id


def test_device_not_found(env, alice):
    resp = env.client.get("/api/v1/devices/ac_notexist", headers=alice)
    assert resp.status_code == 404
    assert resp.json()["code"] == "E1003"


def test_capabilities_query(env, alice):
    device_id = bind_device(env.client, alice, device_type="ac").json()["data"]["device_id"]
    resp = env.client.get(f"/api/v1/devices/{device_id}/capabilities", headers=alice)
    assert resp.status_code == 200
    actions = {c["action"] for c in resp.json()["data"]}
    assert {"turn_on", "turn_off", "set_temperature", "set_mode"} == actions


def test_guest_cannot_bind_but_can_query(env, alice):
    device_id = bind_device(env.client, alice).json()["data"]["device_id"]
    set_role(env, "alice", "guest")

    resp = bind_device(env.client, alice, device_type="light")
    assert resp.status_code == 403
    assert resp.json()["code"] == "E1007"

    resp = env.client.get(f"/api/v1/devices/{device_id}", headers=alice)
    assert resp.status_code == 200
