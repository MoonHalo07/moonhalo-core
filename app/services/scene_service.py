"""场景业务逻辑：CRUD、运行（逐步骤走风险确认流）、内置模板与定时调度。"""

from datetime import datetime

from sqlalchemy.orm import Session

from app.core.errors import E1003, E1005, E1009, err
from app.models import Device, DeviceCapability, HomeMember, Scene, SceneStep
from app.schemas.scene import SceneCreateRequest, SceneStepIn, SceneUpdateRequest
from app.services import action_service, emergency_service
from app.services.device_service import get_owned_device
from app.services.validation import validate_params

# 内置四大场景模板：按「设备类型 → 动作」描述，创建场景时若未提供步骤则自动匹配家庭设备填充
SCENE_TEMPLATES: dict[str, list[tuple[str, str, dict]]] = {
    "morning": [
        ("light", "turn_on", {}),
        ("curtain", "open", {}),
    ],
    "away": [
        ("light", "turn_off", {}),
        ("ac", "turn_off", {}),
        ("curtain", "close", {}),
    ],
    "home": [
        ("light", "turn_on", {}),
        ("ac", "turn_on", {}),
        ("curtain", "open", {}),
    ],
    "sleep": [
        ("light", "turn_off", {}),
        ("curtain", "close", {}),
    ],
}

VALID_SCENE_TYPES = set(SCENE_TEMPLATES) | {"custom"}


# ---------- 创建 / 更新 ----------

def create_scene(db: Session, member: HomeMember, req: SceneCreateRequest) -> dict:
    _validate_trigger(req.trigger, req.schedule_time)

    steps = list(req.steps)
    if not steps and req.scene_type in SCENE_TEMPLATES:
        steps = _auto_fill_steps(db, member, req.scene_type)

    scene = Scene(
        home_id=member.home_id,
        name=req.name,
        scene_type=req.scene_type,
        enabled=True,
        trigger=req.trigger,
        schedule_time=req.schedule_time,
    )
    db.add(scene)
    db.flush()  # 先落主键，保证步骤外键成立

    _replace_steps(db, member, scene, steps)
    db.commit()
    db.refresh(scene)
    return _scene_out(db, scene)


def update_scene(db: Session, member: HomeMember, scene_id: int, req: SceneUpdateRequest) -> dict:
    scene = _get_owned_scene(db, member, scene_id)

    if req.name is not None:
        scene.name = req.name
    if req.scene_type is not None:
        scene.scene_type = req.scene_type
    if req.enabled is not None:
        scene.enabled = req.enabled
    if req.trigger is not None:
        scene.trigger = req.trigger
    if req.schedule_time is not None or req.trigger is not None:
        scene.schedule_time = req.schedule_time
    _validate_trigger(scene.trigger, scene.schedule_time)

    if req.steps is not None:
        db.query(SceneStep).filter(SceneStep.scene_id == scene.id).delete()
        _replace_steps(db, member, scene, list(req.steps))

    db.commit()
    db.refresh(scene)
    return _scene_out(db, scene)


# ---------- 查询 / 删除 ----------

def list_scenes(db: Session, member: HomeMember) -> list[dict]:
    scenes = (
        db.query(Scene).filter(Scene.home_id == member.home_id).order_by(Scene.id).all()
    )
    return [_scene_out(db, s) for s in scenes]


def get_scene(db: Session, member: HomeMember, scene_id: int) -> dict:
    return _scene_out(db, _get_owned_scene(db, member, scene_id))


def delete_scene(db: Session, member: HomeMember, scene_id: int) -> dict:
    scene = _get_owned_scene(db, member, scene_id)
    db.query(SceneStep).filter(SceneStep.scene_id == scene.id).delete()
    db.delete(scene)
    db.commit()
    return {"deleted": scene_id}


# ---------- 运行 ----------

def run_scene(db: Session, member: HomeMember, scene_id: int) -> dict:
    """运行场景：逐步骤发起动作，低风险直接执行，高风险转待确认，全程留痕。"""
    if emergency_service.is_emergency_stop(db, member.home_id):
        raise err(E1009, "emergency stop active")

    scene = _get_owned_scene(db, member, scene_id)
    if not scene.enabled:
        raise err(E1005, "scene is disabled")

    steps = (
        db.query(SceneStep)
        .filter(SceneStep.scene_id == scene.id)
        .order_by(SceneStep.sort_order, SceneStep.id)
        .all()
    )
    if not steps:
        raise err(E1005, "scene has no steps")

    executed, pending, failed = [], [], []
    for step in steps:
        try:
            result = action_service.create_action(
                db, member, step.device_id, step.action, step.params, source="scene"
            )
        except Exception as e:  # 单个步骤失败不阻断后续步骤
            failed.append(
                {"device_id": step.device_id, "action": step.action, "reason": str(e)}
            )
            db.rollback()  # 回滚本步骤残留的未提交改动，避免影响后续
            continue
        if result.get("requires_confirmation"):
            pending.append(
                {"device_id": step.device_id, "action": step.action, "action_id": result["action_id"]}
            )
        else:
            executed.append(
                {"device_id": step.device_id, "action": step.action, "action_id": result["action_id"]}
            )

    return {
        "scene_id": scene.id,
        "executed": executed,
        "pending_confirmation": pending,
        "failed": failed,
    }


# ---------- 定时调度 ----------

def get_due_scenes(db: Session, now: datetime) -> list[dict]:
    """返回当前时刻到点、启用中的定时场景（供后台调度器调用）。"""
    hhmm = now.strftime("%H:%M")
    scenes = (
        db.query(Scene)
        .filter(
            Scene.enabled.is_(True),
            Scene.trigger == "schedule",
            Scene.schedule_time == hhmm,
        )
        .all()
    )
    return [{"id": s.id, "home_id": s.home_id, "name": s.name} for s in scenes]


# ---------- 内部 ----------

def _auto_fill_steps(db: Session, member: HomeMember, scene_type: str) -> list[SceneStepIn]:
    """按模板为家庭已有设备自动生成步骤（家庭内同类型设备取最早绑定的一台）。"""
    devices = (
        db.query(Device).filter(Device.home_id == member.home_id).order_by(Device.created_at).all()
    )
    by_type: dict[str, str] = {}
    for d in devices:
        by_type.setdefault(d.device_type, d.id)

    steps: list[SceneStepIn] = []
    order = 0
    for device_type, action, params in SCENE_TEMPLATES[scene_type]:
        device_id = by_type.get(device_type)
        if device_id is None:
            continue
        steps.append(
            SceneStepIn(device_id=device_id, action=action, params=params, sort_order=order)
        )
        order += 1
    return steps


def _replace_steps(db: Session, member: HomeMember, scene: Scene, steps: list[SceneStepIn]) -> None:
    for step in steps:
        _validate_step(db, member, step.device_id, step.action, step.params)
        db.add(
            SceneStep(
                scene_id=scene.id,
                device_id=step.device_id,
                action=step.action,
                params=step.params,
                sort_order=step.sort_order,
            )
        )


def _validate_step(db: Session, member: HomeMember, device_id: str, action: str, params: dict) -> None:
    """校验步骤：设备归属 + 动作能力 + 参数 schema。"""
    device = get_owned_device(db, member, device_id)
    cap = (
        db.query(DeviceCapability)
        .filter(DeviceCapability.device_id == device.id, DeviceCapability.action == action)
        .first()
    )
    if cap is None:
        raise err(E1005, f"unsupported action: {action} for device {device_id}")
    valid, reason = validate_params(cap.params_schema, params)
    if not valid:
        raise err(E1005, f"invalid params for {action}: {reason}")


def _validate_trigger(trigger: str, schedule_time: str | None) -> None:
    if trigger == "schedule" and not schedule_time:
        raise err(E1005, "schedule_time is required when trigger is 'schedule'")


def _get_owned_scene(db: Session, member: HomeMember, scene_id: int) -> Scene:
    scene = db.get(Scene, scene_id)
    if scene is None:
        raise err(E1003, "scene not found")
    if scene.home_id != member.home_id:
        raise err(E1003, "scene not found")
    return scene


def _scene_out(db: Session, scene: Scene) -> dict:
    steps = (
        db.query(SceneStep)
        .filter(SceneStep.scene_id == scene.id)
        .order_by(SceneStep.sort_order, SceneStep.id)
        .all()
    )
    return {
        "id": scene.id,
        "name": scene.name,
        "scene_type": scene.scene_type,
        "enabled": scene.enabled,
        "trigger": scene.trigger,
        "schedule_time": scene.schedule_time,
        "steps": [
            {
                "device_id": s.device_id,
                "action": s.action,
                "params": s.params,
                "sort_order": s.sort_order,
            }
            for s in steps
        ],
        "created_at": scene.created_at.isoformat() if scene.created_at else None,
        "updated_at": scene.updated_at.isoformat() if scene.updated_at else None,
    }
