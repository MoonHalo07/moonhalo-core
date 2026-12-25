from datetime import datetime, timedelta, timezone

import jwt

from app.config import get_settings

from conftest import register_and_headers


def test_register_success(env):
    resp = env.client.post(
        "/api/v1/auth/register", json={"username": "alice", "password": "secret123"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["access_token"]
    assert body["data"]["expires_in"] == get_settings().jwt_expire_seconds


def test_register_duplicate_username(env):
    register_and_headers(env.client, "alice")
    resp = env.client.post(
        "/api/v1/auth/register", json={"username": "alice", "password": "secret123"}
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "E1008"


def test_login_success(env):
    register_and_headers(env.client, "alice")
    resp = env.client.post(
        "/api/v1/auth/login", json={"username": "alice", "password": "secret123"}
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["access_token"]


def test_login_wrong_password(env):
    register_and_headers(env.client, "alice")
    resp = env.client.post(
        "/api/v1/auth/login", json={"username": "alice", "password": "wrong-pass"}
    )
    assert resp.status_code == 401
    assert resp.json()["code"] == "E1001"


def test_no_token_rejected(env):
    resp = env.client.get("/api/v1/users/me")
    assert resp.status_code == 401
    assert resp.json()["code"] == "E1001"


def test_expired_token_rejected(env):
    settings = get_settings()
    expired = jwt.encode(
        {
            "sub": "1",
            "iat": datetime.now(timezone.utc) - timedelta(hours=2),
            "exp": datetime.now(timezone.utc) - timedelta(hours=1),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    resp = env.client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {expired}"}
    )
    assert resp.status_code == 401
    assert resp.json()["code"] == "E1001"
