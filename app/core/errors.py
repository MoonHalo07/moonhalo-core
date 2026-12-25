"""统一异常与异常码。响应结构: {"code": "E1xxx", "trace_id": ..., "message": ..., "detail": {...}}"""


class AppError(Exception):
    def __init__(self, code: str, http_status: int, message: str, detail: dict | None = None):
        self.code = code
        self.http_status = http_status
        self.message = message
        self.detail = detail or {}
        super().__init__(message)


# 认证与权限
E1001 = ("E1001", 401)  # 未认证 / token 无效或过期
E1002 = ("E1002", 403)  # 设备不属于当前用户家庭（越权）
E1003 = ("E1003", 404)  # 资源不存在
E1005 = ("E1005", 422)  # 参数校验失败 / 不支持的协议
E1006 = ("E1006", 503)  # 设备离线
E1007 = ("E1007", 403)  # 角色权限不足
E1008 = ("E1008", 409)  # 资源冲突（如用户名已存在）
E1009 = ("E1009", 409)  # 紧急停止已激活，AI 自动操作被冻结
E5000 = ("E5000", 500)  # 内部错误
E5001 = ("E5001", 500)  # 设备执行失败（含 fail_reason）


def err(code_pair: tuple[str, int], message: str, detail: dict | None = None) -> AppError:
    return AppError(code_pair[0], code_pair[1], message, detail)
