"""W2 Redis 状态缓存测试：验证不可用时的优雅降级（不抛异常、不阻塞主链路）。"""

from app.core import redis as redis_cache


def test_cache_get_returns_none_when_unavailable():
    # 测试环境无 Redis，应返回 None 而非抛异常
    assert redis_cache.cache_get_state("nonexistent_device") is None


def test_cache_set_swallows_errors():
    # 测试环境无 Redis，写入应静默成功（不抛异常）
    redis_cache.cache_set_state("some_device", {"power": "on"})


def test_state_key_format():
    assert redis_cache.state_key("ac_123") == "smarthome:device_state:ac_123"
