"""动作反向映射：用于回滚（撤销一次已执行的动作）。

- 开关/开合类动作有明确反向动作；
- 参数类动作（set_*）需从「执行前状态快照」恢复原值；
- 单向动作（return_to_dock / stop）不可回滚。
"""

# 参数类动作 → 恢复时从 state_before 读取的字段名
_ROLLBACK_PARAM_KEY = {
    "set_temperature": "temperature",
    "set_mode": "mode",
    "set_brightness": "brightness",
    "set_position": "position",
}

_SIMPLE_REVERSE = {
    "turn_on": ("turn_off", {}),
    "turn_off": ("turn_on", {}),
    "open": ("close", {}),
    "close": ("open", {}),
    "start_clean": ("return_to_dock", {}),
}


def compute_reverse(action: str, state_before: dict | None) -> tuple[str | None, dict | None]:
    """返回 (反向动作, 反向参数)；不可回滚时返回 (None, None)。"""
    if action in _SIMPLE_REVERSE:
        return _SIMPLE_REVERSE[action]
    if action in _ROLLBACK_PARAM_KEY:
        key = _ROLLBACK_PARAM_KEY[action]
        if state_before and key in state_before:
            return (action, {key: state_before[key]})
        return (None, None)  # 无执行前状态，无法恢复
    return (None, None)
