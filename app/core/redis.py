"""Redis 状态缓存封装（同步、惰性连接、不可用时优雅降级）。

用途：设备状态的快速读取缓存，替代每次实时查询真实设备。
降级策略：Redis 不可用（如测试环境/未启动）时静默降级，
不影响主链路——实时查询仍可直连设备，cached=true 回退到 DB state_cache。
"""

import json
from typing import Any

from app.config import get_settings

_settings = get_settings()
_client = None


def _get_client():
    global _client
    if _client is None:
        import redis

        _client = redis.Redis.from_url(
            _settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _client


def state_key(device_id: str) -> str:
    return f"smarthome:device_state:{device_id}"


def cache_get_state(device_id: str) -> dict[str, Any] | None:
    """读取设备状态缓存；Redis 不可用或未命中时返回 None。"""
    try:
        raw = _get_client().get(state_key(device_id))
    except Exception:
        return None
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None


def cache_set_state(device_id: str, state: dict[str, Any], ttl: int = 300) -> None:
    """写入设备状态缓存（含 updated_at）；Redis 不可用时静默跳过。"""
    try:
        _get_client().set(state_key(device_id), json.dumps(state, default=str), ex=ttl)
    except Exception:
        pass
