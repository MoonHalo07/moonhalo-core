"""动作请求与风险确认流：低风险直接执行，高风险转待确认，支持回滚，全程留痕。"""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.adapters.base import DeviceOfflineError
from app.core.errors import AppError, E1003, E1005, E1008, E1009, err
from app.models import ActionLog, Device, DeviceCapability, HomeMember
from app.services import emergency_service, notifier
from app.services.adapter_registry import registry
from app.services.device_service import execute_action, get_owned_device
from app.services.reverse import compute_reverse
from app.services.settings_service import resolve_risk_level
from app.services.validation import validate_params

_CONFIRM_LEVEL = "L2"
_LEVEL_ORDER = {"L0": 0, "L1": 1, "L2": 2, "L3": 3}
_AUTO_SOURCES = ("ai", "scene")


def _needs_confirmation(level: str) -> bool:
    return _LEVEL_ORDER.get(level, 0) >= _LEVEL_ORDER[_CONFIRM_LEVEL]


def create_action(
    db: Session, member: HomeMember, device_id: str, action: str, params: dict, source: str
) -> dict:
    """发起动作请求：低风险直接执行，高风险（L2+）转待确认。"""
    # 急停期间冻结 AI / 场景自动操作；手动（user）仍可用
    if source in _AUTO_SOURCES and emergency_service.is_emergency_stop(db, member.home_id):
        raise err(E1009, "emergency stop active")

    device = get_owned_device(db, member, device_id)
    cap = (
        db.query(DeviceCapability)
        .filter(DeviceCapability.device_id == device.id, DeviceCapability.action == action)
        .first()
    )
    if cap is None:
        raise err(E1005, f"unsupported action: {action}")
    valid, reason = validate_params(cap.params_schema, params)
    if not valid:
        raise err(E1005, f"invalid params: {reason}")

    level = resolve_risk_level(
        db, member.home_id, device.id, device.device_type, action, cap.risk_level
    )

    log = ActionLog(
        home_id=member.home_id,
        device_id=device.id,
        action=action,
        params=params or {},
        risk_level=level,
        source=source,
        status="requested",
        requested_by=member.user_id,
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    if _needs_confirmation(level):
        notifier.notify_confirmation(member.home_id, log.id, device.name, action, level)
        return {"status": "requested", "action_id": log.id, "requires_confirmation": True}

    return _execute_log(db, log, device, action, params, confirmed_by=None)


def confirm_action(db: Session, member: HomeMember, action_id: int) -> dict:
    """确认执行一条待确认动作。"""
    log = _get_pending(db, member, action_id)
    device = db.get(Device, log.device_id)
    if device is None or device.home_id != member.home_id:
        log.status = "failed"
        log.fail_reason = "device_gone"
        log.confirmed_by = member.user_id
        log.resolved_at = datetime.now(timezone.utc)
        db.commit()
        raise err(E1003, "device not found")
    cap = (
        db.query(DeviceCapability)
        .filter(DeviceCapability.device_id == log.device_id, DeviceCapability.action == log.action)
        .first()
    )
    if cap is None:
        log.status = "failed"
        log.fail_reason = "capability_no_longer_exists"
        log.confirmed_by = member.user_id
        log.resolved_at = datetime.now(timezone.utc)
        db.commit()
        raise err(E1005, f"action no longer supported: {log.action}")
    return _execute_log(db, log, device, log.action, log.params, confirmed_by=member.user_id)


def deny_action(db: Session, member: HomeMember, action_id: int) -> dict:
    """拒绝一条待确认动作（不执行）。"""
    log = _get_pending(db, member, action_id)
    log.status = "denied"
    log.confirmed_by = member.user_id
    log.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "denied", "action_id": log.id}


def rollback_action(db: Session, member: HomeMember, action_id: int) -> dict:
    """回滚一条已执行的动作：执行反向动作恢复原状。"""
    log = db.get(ActionLog, action_id)
    if log is None or log.home_id != member.home_id:
        raise err(E1003, "action not found")
    if log.status != "executed":
        raise err(E1008, f"action is {log.status}, not executed")
    if log.rolled_back:
        raise err(E1008, "action already rolled back")
    if not log.rollback_action:
        raise err(E1005, "action not reversible")

    device = db.get(Device, log.device_id)
    if device is None or device.home_id != member.home_id:
        raise err(E1003, "device not found")

    now = datetime.now(timezone.utc)
    try:
        result = execute_action(db, device, log.rollback_action, log.rollback_params or {})
    except AppError as e:
        db.add(
            ActionLog(
                home_id=member.home_id,
                device_id=log.device_id,
                action=log.rollback_action,
                params=log.rollback_params or {},
                risk_level=log.risk_level,
                source="rollback",
                status="failed",
                fail_reason=f"{e.code}:{e.message}",
                requested_by=member.user_id,
                resolved_at=now,
            )
        )
        db.commit()
        raise

    log.rolled_back = True
    log.rolled_back_at = now
    db.add(
        ActionLog(
            home_id=member.home_id,
            device_id=log.device_id,
            action=log.rollback_action,
            params=log.rollback_params or {},
            risk_level=log.risk_level,
            source="rollback",
            status="executed",
            requested_by=member.user_id,
            confirmed_by=member.user_id,
            resolved_at=now,
        )
    )
    db.commit()
    return {
        "status": "rolled_back",
        "action_id": log.id,
        "rollback_action": log.rollback_action,
        "state": result["state"],
    }


def list_actions(db: Session, member: HomeMember, status: str | None = None) -> list[dict]:
    query = db.query(ActionLog).filter(ActionLog.home_id == member.home_id)
    if status:
        query = query.filter(ActionLog.status == status)
    logs = query.order_by(ActionLog.id.desc()).limit(100).all()
    return [_log_out(a) for a in logs]


def _get_pending(db: Session, member: HomeMember, action_id: int) -> ActionLog:
    log = db.get(ActionLog, action_id)
    if log is None or log.home_id != member.home_id:
        raise err(E1003, "action not found")
    if log.status != "requested":
        raise err(E1008, f"action already {log.status}")
    return log


def _execute_log(
    db: Session,
    log: ActionLog,
    device: Device,
    action: str,
    params: dict,
    confirmed_by: int | None,
) -> dict:
    now = datetime.now(timezone.utc)
    # 记录执行前状态与反向动作，供回滚使用
    state_before = _read_state(device)
    rev_action, rev_params = compute_reverse(action, state_before)
    log.state_before = state_before
    log.rollback_action = rev_action
    log.rollback_params = rev_params
    try:
        result = execute_action(db, device, action, params)
    except AppError as e:
        log.status = "failed"
        log.fail_reason = f"{e.code}:{e.message}"
        log.confirmed_by = confirmed_by
        log.resolved_at = now
        db.commit()
        raise
    log.status = "executed"
    log.confirmed_by = confirmed_by
    log.resolved_at = now
    db.commit()
    return {"status": "executed", "action_id": log.id, "state": result["state"]}


def _read_state(device: Device) -> dict | None:
    """读取执行前状态；离线时回退到 DB 缓存。"""
    adapter = registry.get(device.protocol)
    try:
        return adapter.get_state(device)
    except DeviceOfflineError:
        return device.state_cache
    except Exception:
        return device.state_cache


def _log_out(a: ActionLog) -> dict:
    return {
        "id": a.id,
        "device_id": a.device_id,
        "action": a.action,
        "params": a.params,
        "risk_level": a.risk_level,
        "source": a.source,
        "status": a.status,
        "fail_reason": a.fail_reason,
        "rollback_action": a.rollback_action,
        "rolled_back": a.rolled_back,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
    }
