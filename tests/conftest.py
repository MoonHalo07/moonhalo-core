import os

# 必须在导入 app 之前设置，保证 config 缓存使用测试库
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["SCENE_SCHEDULER_ENABLED"] = "false"

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  注册全部模型
from app.db import Base, get_db
from app.main import app as fastapi_app
from app.models import HomeMember, User
from app.services.adapter_registry import registry


@pytest.fixture()
def env():
    """每个用例独立重建测试库 + 清空 Mock 状态。"""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    fastapi_app.dependency_overrides[get_db] = override_get_db
    registry.get("mock")._states.clear()

    with TestClient(fastapi_app) as client:
        yield SimpleNamespace(client=client, Session=testing_session)

    fastapi_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def register_and_headers(client, username: str, password: str = "secret123") -> dict:
    resp = client.post(
        "/api/v1/auth/register", json={"username": username, "password": password}
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def bind_device(client, headers, device_type="ac", name=None, protocol="mock", adapter_config=None):
    payload = {
        "name": name or f"test-{device_type}",
        "device_type": device_type,
        "protocol": protocol,
        "adapter_config": adapter_config or {},
    }
    return client.post("/api/v1/devices", json=payload, headers=headers)


def set_role(env, username: str, role: str) -> None:
    db = env.Session()
    user = db.query(User).filter(User.username == username).one()
    member = db.query(HomeMember).filter(HomeMember.user_id == user.id).one()
    member.role = role
    db.commit()
    db.close()


@pytest.fixture()
def alice(env) -> dict:
    return register_and_headers(env.client, "alice")
