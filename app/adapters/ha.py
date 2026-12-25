"""Home Assistant 适配器：通过 HA REST API 控制设备（同步 httpx）。

adapter_config 配置示例：
{
  "entity_id": "climate.living_room",      # HA 实体 ID（必填）
  "base_url": "http://homeassistant:8123", # HA 地址（必填）
  "token": "eyJ..."                        # HA 长期访问令牌；为空则回退全局配置 HA_TOKEN
}

行为：
  - get_state：GET /api/states/{entity_id}，映射为统一状态模型
  - execute：POST /api/services/{domain}/{service}，按 action 映射 domain/service
"""

from typing import Any, ClassVar

import httpx

from app.adapters.base import DeviceAdapter, DeviceOfflineError, ExecResult
from app.config import get_settings
from app.services.capability_defaults import DEFAULT_CAPABILITIES

# action -> (HA domain, HA service)
_ACTION_MAP: dict[str, tuple[str, str]] = {
    "turn_on": ("homeassistant", "turn_on"),
    "turn_off": ("homeassistant", "turn_off"),
    "set_temperature": ("climate", "set_temperature"),
    "set_mode": ("climate", "set_hvac_mode"),
    "set_brightness": ("light", "turn_on"),
    "open": ("cover", "open_cover"),
    "close": ("cover", "close_cover"),
    "stop": ("cover", "stop_cover"),
    "set_position": ("cover", "set_cover_position"),
    "start_clean": ("vacuum", "start"),
    "return_to_dock": ("vacuum", "return_to_base"),
}


class HomeAssistantAdapter(DeviceAdapter):
    protocol: ClassVar[str] = "ha"

    def __init__(self, client: httpx.Client | None = None) -> None:
        # client 用于测试注入 fake；生产环境惰性创建
        self._client = client
        self._settings = get_settings()

    # ----- 接口实现 -----

    def get_state(self, device) -> dict[str, Any]:
        entity = self._entity(device)
        try:
            resp = self._get_client(device).get(
                f"{self._base_url(device)}/api/states/{entity}", timeout=5.0
            )
        except httpx.HTTPError as exc:
            raise DeviceOfflineError(f"ha request failed: {exc}") from exc
        if resp.status_code == 404:
            raise DeviceOfflineError(f"ha entity not found: {entity}")
        if resp.status_code >= 400:
            raise DeviceOfflineError(f"ha error {resp.status_code}")
        return self._map_state(device.device_type, resp.json())

    def execute(self, device, action: str, params: dict[str, Any]) -> ExecResult:
        domain, service = _ACTION_MAP.get(action, ("", ""))
        if not domain:
            return ExecResult(False, "unsupported_action")
        entity = self._entity(device)
        body = {"entity_id": entity}
        body.update(params or {})
        try:
            resp = self._get_client(device).post(
                f"{self._base_url(device)}/api/services/{domain}/{service}",
                json=body,
                timeout=10.0,
            )
        except httpx.HTTPError as exc:
            return ExecResult(False, f"ha_request_failed:{exc}")
        if resp.status_code >= 400:
            return ExecResult(False, f"ha_error_{resp.status_code}")
        return ExecResult(True)

    def capabilities(self, device_type: str) -> list[dict[str, Any]]:
        caps = DEFAULT_CAPABILITIES.get(device_type)
        if caps is None:
            raise ValueError(f"unknown device_type: {device_type}")
        return [{"action": a, "params_schema": s, "risk_level": r} for a, s, r in caps]

    # ----- 内部 -----

    def _get_client(self, device) -> httpx.Client:
        if self._client is not None:
            return self._client
        cfg = device.adapter_config or {}
        token = cfg.get("token") or self._settings.ha_token
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return httpx.Client(headers=headers, timeout=10.0)

    def _base_url(self, device) -> str:
        cfg = device.adapter_config or {}
        base = cfg.get("base_url") or self._settings.ha_base_url
        if not base:
            raise DeviceOfflineError("ha adapter missing base_url")
        return base.rstrip("/")

    @staticmethod
    def _entity(device) -> str:
        entity = (device.adapter_config or {}).get("entity_id")
        if not entity:
            raise DeviceOfflineError(f"ha device {device.id} missing entity_id")
        return entity

    @staticmethod
    def _map_state(device_type: str, raw: dict[str, Any]) -> dict[str, Any]:
        state = raw.get("state")
        attr = raw.get("attributes") or {}
        if device_type == "ac":
            return {
                "power": "off" if state == "off" else "on",
                "temperature": attr.get("temperature"),
                "mode": attr.get("hvac_mode"),
            }
        if device_type == "light":
            return {
                "power": "off" if state == "off" else "on",
                "brightness": attr.get("brightness"),
            }
        if device_type == "curtain":
            return {"position": attr.get("current_position")}
        if device_type == "plug":
            return {"power": "off" if state == "off" else "on"}
        if device_type == "vacuum":
            return {"status": state}
        return {"raw_state": state}
