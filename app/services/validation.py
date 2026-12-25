"""动作参数校验：核心控制层与适配器共用的唯一校验实现。

与 MockAdapter 内联校验逻辑等价，抽取到公共层，
供「手动控制接口」等核心控制层在调用适配器之前先做参数校验。
"""

from typing import Any


def validate_params(schema: dict[str, Any], params: dict[str, Any]) -> tuple[bool, str]:
    """按 params_schema 校验动作参数。

    返回 (是否通过, 失败原因)。schema 规则：
      - enum: 值必须在枚举内
      - type=int: 值必须是整数（排除 bool），且满足 min/max
    """
    params = params or {}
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
