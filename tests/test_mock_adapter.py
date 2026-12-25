from types import SimpleNamespace

import pytest

from app.adapters.base import DeviceOfflineError
from app.adapters.mock import MockAdapter


def make_device(device_id="dev_1", device_type="ac", adapter_config=None):
    return SimpleNamespace(
        id=device_id, device_type=device_type, adapter_config=adapter_config or {}
    )


@pytest.fixture()
def adapter():
    return MockAdapter()


@pytest.mark.parametrize("device_type", ["ac", "light", "curtain", "plug", "vacuum"])
def test_capabilities_complete(adapter, device_type):
    caps = adapter.capabilities(device_type)
    assert caps
    for cap in caps:
        assert cap["action"]
        assert isinstance(cap["params_schema"], dict)
        assert cap["risk_level"] in {"L0", "L1", "L2", "L3"}


def test_set_temperature_out_of_range(adapter):
    device = make_device()
    assert not adapter.execute(device, "set_temperature", {"temperature": 15}).success
    assert not adapter.execute(device, "set_temperature", {"temperature": 31}).success


def test_set_temperature_in_range_and_readback(adapter):
    device = make_device()
    result = adapter.execute(device, "set_temperature", {"temperature": 26})
    assert result.success
    assert adapter.get_state(device)["temperature"] == 26


def test_turn_on_readback(adapter):
    device = make_device(device_type="light")
    adapter.execute(device, "turn_on", {})
    assert adapter.get_state(device)["power"] == "on"


def test_offline_injection(adapter):
    device = make_device(adapter_config={"fault_injection": {"offline": True}})
    with pytest.raises(DeviceOfflineError):
        adapter.get_state(device)


def test_fail_action_injection(adapter):
    device = make_device(
        device_type="light",
        adapter_config={"fault_injection": {"fail_actions": ["turn_on"]}},
    )
    result = adapter.execute(device, "turn_on", {})
    assert not result.success
    assert result.reason == "injected_failure"


def test_timeout_injection(adapter):
    device = make_device(
        adapter_config={
            "fault_injection": {
                "exec_timeout_actions": ["set_temperature"],
                "timeout_seconds": 0.1,
            }
        }
    )
    result = adapter.execute(device, "set_temperature", {"temperature": 26})
    assert not result.success
    assert result.reason == "timeout"


def test_state_mismatch_injection(adapter):
    device = make_device(
        adapter_config={"fault_injection": {"state_mismatch_actions": ["set_temperature"]}}
    )
    result = adapter.execute(device, "set_temperature", {"temperature": 26})
    assert result.success
    # 执行成功但回读值与期望不符（为 W2+ 重试/回滚测试预留）
    assert adapter.get_state(device)["temperature"] != 26


def test_unsupported_action(adapter):
    device = make_device(device_type="plug")
    result = adapter.execute(device, "set_temperature", {"temperature": 26})
    assert not result.success
    assert result.reason == "unsupported_action"


def test_missing_param_and_invalid_enum(adapter):
    device = make_device()
    assert not adapter.execute(device, "set_temperature", {}).success
    result = adapter.execute(device, "set_mode", {"mode": "turbo"})
    assert not result.success
    assert result.reason.startswith("invalid_enum")
