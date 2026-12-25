"""自然语言命令解析：AI 管家理解意图 → 结构化动作请求（只解析，不执行）。

安全边界：AI 返回的 device_id / action / params 全部经服务端校验，
设备归属、能力声明、参数 schema 一项不过就判为解析失败，杜绝 AI「幻觉」直通设备。
"""

from sqlalchemy.orm import Session

from app.models import Device, DeviceCapability, HomeMember
from app.services import emergency_service
from app.services.llm import LLMClient
from app.services.settings_service import resolve_risk_level
from app.services.validation import validate_params

# L2 及以上动作执行前需用户确认
_CONFIRM_LEVEL = "L2"
_LEVEL_ORDER = {"L0": 0, "L1": 1, "L2": 2, "L3": 3}


def _needs_confirmation(level: str) -> bool:
    return _LEVEL_ORDER.get(level, 0) >= _LEVEL_ORDER[_CONFIRM_LEVEL]


def process_command(db: Session, member: HomeMember, text: str, llm: LLMClient | None = None) -> dict:
    # 急停期间 AI 管家停摆
    if emergency_service.is_emergency_stop(db, member.home_id):
        return {"parsed": False, "reason": "emergency_stop"}

    llm = llm if llm is not None else LLMClient()

    # 1. 家庭设备清单（含能力）
    devices = db.query(Device).filter(Device.home_id == member.home_id).all()
    device_view = []
    for d in devices:
        caps = (
            db.query(DeviceCapability).filter(DeviceCapability.device_id == d.id).all()
        )
        device_view.append(
            {
                "device_id": d.id,
                "name": d.name,
                "device_type": d.device_type,
                "actions": [c.action for c in caps],
            }
        )
    if not device_view:
        return {"parsed": False, "reason": "no_devices"}

    # 2. 调模型解析意图
    call = llm.complete_with_tools(_build_system_prompt(device_view), text, _build_tools(device_view))
    if call is None:
        return {"parsed": False, "reason": "model_not_configured_or_no_call"}
    if call.name != "control_device":
        return {"parsed": False, "reason": f"unexpected_tool:{call.name}"}

    args = call.arguments or {}

    # 3. 边界闸口：逐项校验 AI 输出
    device_id = args.get("device_id")
    if not isinstance(device_id, str) or not device_id:
        return {"parsed": False, "reason": "invalid_device"}
    device = db.get(Device, device_id)
    if device is None or device.home_id != member.home_id:
        return {"parsed": False, "reason": "invalid_device"}

    action = args.get("action")
    cap = (
        db.query(DeviceCapability)
        .filter(DeviceCapability.device_id == device.id, DeviceCapability.action == action)
        .first()
    )
    if cap is None:
        return {"parsed": False, "reason": f"unsupported_action:{action}"}

    params = args.get("params") or {}
    if not isinstance(params, dict):
        return {"parsed": False, "reason": "invalid_params:not_object"}
    valid, reason = validate_params(cap.params_schema, params)
    if not valid:
        return {"parsed": False, "reason": f"invalid_params:{reason}"}

    level = resolve_risk_level(
        db, member.home_id, device.id, device.device_type, action, cap.risk_level
    )

    return {
        "parsed": True,
        "intent": {
            "device_id": device.id,
            "device_name": device.name,
            "action": action,
            "params": params,
            "risk_level": level,
            "requires_confirmation": _needs_confirmation(level),
        },
    }


def _build_system_prompt(devices: list[dict]) -> str:
    lines = [
        "你是智能家居管家。根据用户指令，调用 control_device 工具控制设备。",
        "可用设备：",
    ]
    for d in devices:
        lines.append(
            f"- {d['device_id']}（{d['name']}，{d['device_type']}）：支持 {', '.join(d['actions'])}"
        )
    lines.append("仅当用户明确要操作设备时才调用工具；闲聊或无关指令不要调用。")
    return "\n".join(lines)


def _build_tools(devices: list[dict]) -> list[dict]:
    all_actions = sorted({a for d in devices for a in d["actions"]})
    return [
        {
            "type": "function",
            "function": {
                "name": "control_device",
                "description": "控制智能家居设备（灯、空调、窗帘、插座、扫地机等）",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "device_id": {"type": "string", "description": "要控制的设备 ID"},
                        "action": {"type": "string", "enum": all_actions},
                        "params": {
                            "type": "object",
                            "description": "动作参数，如 {\"temperature\": 26}",
                        },
                    },
                    "required": ["device_id", "action"],
                },
            },
        }
    ]
