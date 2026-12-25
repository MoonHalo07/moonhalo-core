"""Mock 适配器：5 类虚拟设备 + 故障注入（离线/超时/执行失败/状态不一致）。

故障注入通过 device.adapter_config["fault_injection"] 配置，仅 protocol=mock 生效：
{
  "offline": false,
  "exec_timeout_actions": ["set_temperature"],
  "fail_actions": ["turn_on"],
  "state_mismatch_actions": ["set_position"],
  "timeout_seconds": 6
}
"""

import copy
import time
from typing import Any, ClassVar

from app.adapters.base import DeviceAdapter, DeviceOfflineError, ExecResult
from app.services.capability_defaults import DEFAULT_CAPABILITIES


class MockAdapter(DeviceAdapter):
    protocol: ClassVar[str] = "mock"

    DEFAULT_STATES: ClassVar[dict[str, dict[str, Any]]] = {
        "ac": {"power": "off", "temperature": 26, "mode": "cool"},
        "light": {"power": "off", "brightness": 50},
        "curtain": {"position": 0},
        "plug": {"power": "off"},
        "vacuum": {"status": "docked", "battery": 100},
    }

    def __init__(self) -> None:
        # 进程内虚拟状态，key 为 device_id
        self._states: dict[str, dict[str, Any]] = {}

    def init_state(self, device_id: str, device_type: str) -> None:
        self._states[device_id] = copy.deepcopy(self.DEFAULT_STATES[device_type])

    # ----- 接口实现 -----

    def get_state(self, device) -> dict[str, Any]:
        self._ensure_ready(device)
        return copy.deepcopy(self._states[device.id])

    def execute(self, device, action: str, params: dict[str, Any]) -> ExecResult:
        self._ensure_ready(device)
        fi = self._fault(device)
        params = params or {}

        if action in fi.get("exec_timeout_actions", []):
            time.sleep(float(fi.get("timeout_seconds", 6)))
            return ExecResult(False, "timeout")
        if action in fi.get("fail_actions", []):
            return ExecResult(False, "injected_failure")

        caps = {c["action"]: c for c in self.capabilities(device.device_type)}
        cap = caps.get(action)
        if cap is None:
            return ExecResult(False, "unsupported_action")

        valid, reason = self._validate(cap["params_schema"], params)
        if not valid:
            return ExecResult(False, reason)

        state = self._states[device.id]
        self._apply(state, action, params)

        if action in fi.get("state_mismatch_actions", []):
            self._corrupt(state, params)
        return ExecResult(True)

    def capabilities(self, device_type: str) -> list[dict[str, Any]]:
        caps = DEFAULT_CAPABILITIES.get(device_type)
        if caps is None:
            raise ValueError(f"unknown device_type: {device_type}")
        return [{"action": a, "params_schema": s, "risk_level": r} for a, s, r in caps]

    # ----- 内部 -----

    def _fault(self, device) -> dict[str, Any]:
        return (device.adapter_config or {}).get("fault_injection", {})

    def _ensure_ready(self, device) -> None:
        if self._fault(device).get("offline"):
            raise DeviceOfflineError(f"device {device.id} is offline (injected)")
        if device.id not in self._states:
            self.init_state(device.id, device.device_type)

    @staticmethod
    def _validate(schema: dict[str, Any], params: dict[str, Any]) -> tuple[bool, str]:
        for key, rule in (schema or {}).items():
            if key not in params:
                return False, f"missing_param:{key}"
            value = params[key]
            if "enum" in rule:
                if value not in rule["enum"]:
                    return False, f"invalid_enum:{key}"
            elif rule.get("type") == "int":
                if isinstance(value, bool) or not isinstance(value, int):
                    return False, f"invalid_type:{key}"
                if "min" in rule and value < rule["min"]:
                    return False, f"param_out_of_range:{key}"
                if "max" in rule and value > rule["max"]:
                    return False, f"param_out_of_range:{key}"
        return True, ""

    @staticmethod
    def _apply(state: dict[str, Any], action: str, params: dict[str, Any]) -> None:
        if action == "turn_on":
            state["power"] = "on"
        elif action == "turn_off":
            state["power"] = "off"
        elif action == "set_temperature":
            state["temperature"] = params["temperature"]
        elif action == "set_mode":
            state["mode"] = params["mode"]
        elif action == "set_brightness":
            state["brightness"] = params["brightness"]
        elif action == "open":
            state["position"] = 100
        elif action == "close":
            state["position"] = 0
        elif action == "stop":
            pass
        elif action == "set_position":
            state["position"] = params["position"]
        elif action == "start_clean":
            state["status"] = "cleaning"
        elif action == "return_to_dock":
            state["status"] = "returning"

    @staticmethod
    def _corrupt(state: dict[str, Any], params: dict[str, Any]) -> None:
        """制造回读不一致：执行成功但状态与期望值不符。"""
        if params:
            key = next(iter(params))
            if isinstance(params[key], int) and key in state:
                state[key] = params[key] + 1
        elif "power" in state:
            state["power"] = "off" if state.get("power") == "on" else "on"
