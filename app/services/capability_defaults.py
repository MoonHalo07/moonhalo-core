"""5 类设备的能力声明默认值（唯一数据源）。

risk_level 由服务端在此定义，客户端不能提交或修改。
格式: (action, params_schema, risk_level)
"""

DEFAULT_CAPABILITIES: dict[str, list[tuple[str, dict, str]]] = {
    "ac": [
        ("turn_on", {}, "L0"),
        ("turn_off", {}, "L0"),
        ("set_temperature", {"temperature": {"type": "int", "min": 16, "max": 30}}, "L1"),
        ("set_mode", {"mode": {"enum": ["cool", "heat", "fan", "dry", "auto"]}}, "L1"),
    ],
    "light": [
        ("turn_on", {}, "L0"),
        ("turn_off", {}, "L0"),
        ("set_brightness", {"brightness": {"type": "int", "min": 1, "max": 100}}, "L1"),
    ],
    "curtain": [
        ("open", {}, "L1"),
        ("close", {}, "L1"),
        ("stop", {}, "L1"),
        ("set_position", {"position": {"type": "int", "min": 0, "max": 100}}, "L1"),
    ],
    "plug": [
        ("turn_on", {}, "L0"),
        ("turn_off", {}, "L0"),
    ],
    "vacuum": [
        ("start_clean", {}, "L1"),
        ("return_to_dock", {}, "L1"),
    ],
}
