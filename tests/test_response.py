from conftest import bind_device


def test_success_response_structure(env, alice):
    resp = env.client.get("/api/v1/users/me", headers=alice)
    body = resp.json()
    assert body["code"] == 0
    assert body["trace_id"].startswith("tr_")
    assert body["data"]["role"] == "owner"
    assert resp.headers["X-Trace-Id"] == body["trace_id"]


def test_error_response_structure(env, alice):
    resp = env.client.get("/api/v1/devices/ac_notexist", headers=alice)
    body = resp.json()
    assert body["code"] == "E1003"
    assert body["trace_id"].startswith("tr_")
    assert body["message"]
    assert resp.headers["X-Trace-Id"] == body["trace_id"]


def test_validation_error_structure(env, alice):
    resp = env.client.post(
        "/api/v1/devices",
        json={"name": "", "device_type": "ac", "protocol": "mock"},
        headers=alice,
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "E1005"
    assert "X-Trace-Id" in resp.headers


def test_state_query_and_cache_flow(env, alice):
    device_id = bind_device(env.client, alice).json()["data"]["device_id"]

    # 实时查询
    resp = env.client.get(f"/api/v1/devices/{device_id}/state", headers=alice)
    data = resp.json()["data"]
    assert resp.status_code == 200
    assert data["cached"] is False and data["stale"] is False
    assert data["state"]["power"] == "off"

    # 缓存查询（实时查询已写回缓存）
    resp = env.client.get(f"/api/v1/devices/{device_id}/state?cached=true", headers=alice)
    data = resp.json()["data"]
    assert data["cached"] is True and data["stale"] is True


def test_offline_device_returns_e1006(env, alice):
    device_id = bind_device(
        env.client, alice, device_type="light",
        adapter_config={"fault_injection": {"offline": True}},
    ).json()["data"]["device_id"]

    resp = env.client.get(f"/api/v1/devices/{device_id}/state", headers=alice)
    assert resp.status_code == 503
    assert resp.json()["code"] == "E1006"
