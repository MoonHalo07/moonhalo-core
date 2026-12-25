from conftest import bind_device, register_and_headers


def test_cross_home_device_detail_forbidden(env, alice):
    device_id = bind_device(env.client, alice).json()["data"]["device_id"]
    bob = register_and_headers(env.client, "bob")

    resp = env.client.get(f"/api/v1/devices/{device_id}", headers=bob)
    assert resp.status_code == 403
    assert resp.json()["code"] == "E1002"


def test_cross_home_device_state_forbidden(env, alice):
    device_id = bind_device(env.client, alice).json()["data"]["device_id"]
    bob = register_and_headers(env.client, "bob")

    resp = env.client.get(f"/api/v1/devices/{device_id}/state", headers=bob)
    assert resp.status_code == 403
    assert resp.json()["code"] == "E1002"


def test_list_only_returns_own_home_devices(env, alice):
    bind_device(env.client, alice, device_type="ac")
    bob = register_and_headers(env.client, "bob")
    bind_device(env.client, bob, device_type="light")

    resp = env.client.get("/api/v1/devices", headers=bob)
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["device_type"] == "light"
