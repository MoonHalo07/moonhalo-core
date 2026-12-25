"""AI 模型客户端：OpenAI 兼容 chat completions + 工具调用。

设计要点：
- 模型是可插拔的「员工」：不配置（base_url/api_key 为空）时 enabled=False，主链路不受影响；
- 支持注入 backend（测试用 fake），生产环境惰性创建 httpx 客户端；
- 只负责「理解意图 → 返回工具调用」，不做任何设备执行。
"""

import json
from typing import Any

import httpx

from app.config import get_settings


class ToolCall:
    """AI 返回的一次工具调用。"""

    def __init__(self, name: str, arguments: dict[str, Any]):
        self.name = name
        self.arguments = arguments


class LLMClient:
    def __init__(self, backend: Any | None = None):
        self._backend = backend  # 测试注入：实现 complete_with_tools(system, user, tools)
        self._settings = get_settings()
        self._http: httpx.Client | None = None

    @property
    def enabled(self) -> bool:
        return bool(self._settings.model_base_url and self._settings.model_api_key)

    def complete_with_tools(
        self, system: str, user: str, tools: list[dict[str, Any]]
    ) -> ToolCall | None:
        """返回 AI 的工具调用；无工具调用或模型不可用时返回 None。"""
        if self._backend is not None:
            return self._backend.complete_with_tools(system, user, tools)
        if not self.enabled:
            return None

        resp = self._get_http().post(
            f"{self._settings.model_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {self._settings.model_api_key}"},
            json={
                "model": self._settings.model_name,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "tools": tools,
                "tool_choice": "auto",
                "temperature": 0.1,
            },
            timeout=self._settings.model_timeout_seconds,
        )
        resp.raise_for_status()
        message = resp.json()["choices"][0]["message"]
        calls = message.get("tool_calls") or []
        if not calls:
            return None
        fn = calls[0]["function"]
        return ToolCall(fn["name"], json.loads(fn.get("arguments") or "{}"))

    def _get_http(self) -> httpx.Client:
        if self._http is None:
            self._http = httpx.Client(timeout=self._settings.model_timeout_seconds)
        return self._http
