"""统一成功响应结构。"""

from typing import Any

from app.core.logging import trace_id_var


def ok(data: Any) -> dict:
    return {"code": 0, "trace_id": trace_id_var.get(), "data": data}
