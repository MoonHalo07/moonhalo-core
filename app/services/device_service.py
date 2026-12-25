"""设备业务逻辑：绑定（含能力自动初始化）、归属校验、状态查询与缓存写回、手动控制。"""

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.adapters.base import DeviceOfflineError
from app.core.errors import E1002, E1003, E1005, E1006, E5001, err
from app.core.redis import cache_set_state
from app.models import Device, DeviceCapability, HomeMember
from app.schemas.device import DeviceBindRequest
from app.services.adapter_registry import registry
from app.services.capability_defaults import DEFAULT_CAPABILITIES
from app.services.validation import validate_params


def bind_device(db: Session, member: HomeMember, req: DeviceBindRequest) -> dict:
    # 不支持的协议直接拒绝（支持 mock / mqtt / ha）
    adapter = registry.get(req.protocol)

    if req.device_type not in DEFAULT_CAPABILITIES:
        raise err(E1005, f"unsupported device_type: {req.device_type}")

    # device_id 由服务端生成，客户端不得指定
    device_id = f"{req.device_type}_{uuid.uuid4().hex[:8]}"

    device = Device(
        id=device_id,
        home_id=member.home_id,
        name=req.name,
        device_type=req.device_type,
        protocol=req.protocol,
        adapter_config=req.adapter_config,
        online=True,
    )
    db.add(device)
    db.flush()  # 先落设备主键，保证能力行外键约束成立

    # 能力声明由服务端按 device_type 自动初始化，risk_level 不接受客户端输入
    caps = [
        DeviceCapability(
            device_id=device_id, action=action, params_schema=schema, risk_level=risk
        )
        for action, schema, risk in DEFAULT_CAPABILITIES[req.device_type]
    ]
    db.add_all(caps)

    init_state = getattr(adapter, "init_state", None)
    if callable(init_state):
        init_state(device_id, req.device_type)

    db.commit()
    return _device_out(device, caps)


def list_devices(
    db: Session, member: HomeMember, device_type: str | None, online: bool | None
) -> list[dict]:
    query = db.query(Device).filter(Device.home_id == member.home_id)
    if device_type:
        query = query.filter(Device.device_type == device_type)
    if online is not None:
        query = query.filter(Device.online == online)
    return [_device_out(d) for d in query.order_by(Device.created_at).all()]


def get_owned_device(db: Session, member: HomeMember, device_id: str) -> Device:
    device = db.get(Device, device_id)
    if device is None:
        raise err(E1003, "device not found")
    if device.home_id != member.home_id:
        # 统一返回越权码，不暴露设备是否存在
        raise err(E1002, "device does not belong to your home")
    return device


def get_device_detail(db: Session, member: HomeMember, device_id: str) -> dict:
    return _device_out(get_owned_device(db, member, device_id))


def get_capabilities(db: Session, member: HomeMember, device_id: str) -> list[dict]:
    device = get_owned_device(db, member, device_id)
    caps = (
        db.query(DeviceCapability)
        .filter(DeviceCapability.device_id == device.id)
        .order_by(DeviceCapability.id)
        .all()
    )
    return [_cap_out(c) for c in caps]


def get_state(db: Session, member: HomeMember, device_id: str, cached: bool) -> dict:
    device = get_owned_device(db, member, device_id)

    # cached=true 且存在缓存：返回缓存并打 stale 标记
    if cached and device.state_cache is not None:
        return {
            "device_id": device.id,
            "online": device.online,
            "state": device.state_cache,
            "cached": True,
            "stale": True,
            "updated_at": _iso(device.last_seen_at),
        }

    adapter = registry.get(device.protocol)
    try:
        state = adapter.get_state(device)
    except DeviceOfflineError:
        device.online = False
        db.commit()
        raise err(E1006, "device offline", {"device_id": device.id})

    now = datetime.now(timezone.utc)
    device.online = True
    device.state_cache = state
    device.last_seen_at = now
    db.commit()

    return {
        "device_id": device.id,
        "online": True,
        "state": state,
        "cached": False,
        "stale": False,
        "updated_at": _iso(now),
    }


def control_device(
    db: Session, member: HomeMember, device_id: str, action: str, params: dict
) -> dict:
    """手动控制：绕过 AI，直接经核心控制层执行设备动作（W2）。"""
    device = get_owned_device(db, member, device_id)

    # 1. action 必须在设备能力声明内
    cap = (
        db.query(DeviceCapability)
        .filter(DeviceCapability.device_id == device.id, DeviceCapability.action == action)
        .first()
    )
    if cap is None:
        raise err(E1005, f"unsupported action: {action}")

    # 2. 参数须过 params_schema 校验
    valid, reason = validate_params(cap.params_schema, params)
    if not valid:
        raise err(E1005, f"invalid params: {reason}")

    result = execute_action(db, device, action, params)
    return {
        "device_id": device.id,
        "action": action,
        "success": True,
        "state": result["state"],
    }


def execute_action(db: Session, device: Device, action: str, params: dict) -> dict:
    """执行动作并回读状态写缓存（供手动控制与确认流共用）。"""
    adapter = registry.get(device.protocol)
    try:
        result = adapter.execute(device, action, params or {})
    except DeviceOfflineError:
        device.online = False
        db.commit()
        raise err(E1006, "device offline", {"device_id": device.id})

    if not result.success:
        raise err(E5001, f"device execution failed: {result.reason}", {"reason": result.reason})

    # 回读状态，写回 DB 缓存与 Redis 缓存
    state: dict | None = None
    try:
        state = adapter.get_state(device)
        device.online = True
        device.state_cache = state
        device.last_seen_at = datetime.now(timezone.utc)
        db.commit()
        if state is not None:
            cache_set_state(device.id, state)
    except DeviceOfflineError:
        # 执行成功但回读失败：仍返回成功，状态标记为未知
        state = None

    return {"success": True, "state": state}


def _device_out(device: Device, caps: list[DeviceCapability] | None = None) -> dict:
    out = {
        "device_id": device.id,
        "name": device.name,
        "device_type": device.device_type,
        "protocol": device.protocol,
        "online": device.online,
        "needs_attention": device.needs_attention,
        "created_at": _iso(device.created_at),
    }
    if caps is not None:
        out["capabilities"] = [_cap_out(c) for c in caps]
    return out


def _cap_out(cap: DeviceCapability) -> dict:
    return {
        "action": cap.action,
        "params_schema": cap.params_schema,
        "risk_level": cap.risk_level,
    }


def _iso(dt) -> str | None:
    return dt.isoformat() if dt else None
