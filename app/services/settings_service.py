"""家庭设置业务逻辑：用户喜好档案 + 危险等级覆盖。"""

from sqlalchemy.orm import Session

from app.core.errors import E1002, E1003, E1005, err
from app.models import HomeMember, HomePreference, RiskOverride
from app.schemas.settings import PreferenceUpsertRequest, RiskOverrideUpsertRequest
from app.services.capability_defaults import DEFAULT_CAPABILITIES


# ---------- 用户喜好档案 ----------

def upsert_preference(db: Session, member: HomeMember, req: PreferenceUpsertRequest) -> dict:
    pref = (
        db.query(HomePreference)
        .filter(HomePreference.home_id == member.home_id, HomePreference.key == req.key)
        .first()
    )
    if pref is None:
        pref = HomePreference(home_id=member.home_id, key=req.key, value=req.value)
        db.add(pref)
    else:
        pref.value = req.value
    db.commit()
    db.refresh(pref)  # 加载 server_default 的 updated_at
    return _pref_out(pref)


def list_preferences(db: Session, member: HomeMember) -> list[dict]:
    prefs = (
        db.query(HomePreference)
        .filter(HomePreference.home_id == member.home_id)
        .order_by(HomePreference.key)
        .all()
    )
    return [_pref_out(p) for p in prefs]


def delete_preference(db: Session, member: HomeMember, key: str) -> dict:
    pref = (
        db.query(HomePreference)
        .filter(HomePreference.home_id == member.home_id, HomePreference.key == key)
        .first()
    )
    if pref is None:
        raise err(E1003, "preference not found")
    db.delete(pref)
    db.commit()
    return {"deleted": key}


def _pref_out(pref: HomePreference) -> dict:
    return {
        "key": pref.key,
        "value": pref.value,
        "updated_at": pref.updated_at.isoformat() if pref.updated_at else None,
    }


# ---------- 危险等级覆盖 ----------

def upsert_risk_override(db: Session, member: HomeMember, req: RiskOverrideUpsertRequest) -> dict:
    # 校验 device_type 与 action 必须在服务端能力默认值内（不允许虚构动作）
    caps = DEFAULT_CAPABILITIES.get(req.device_type)
    if caps is None:
        raise err(E1005, f"unsupported device_type: {req.device_type}")
    if req.action not in [a for a, _, _ in caps]:
        raise err(E1005, f"unsupported action: {req.action} for {req.device_type}")

    override = (
        db.query(RiskOverride)
        .filter(
            RiskOverride.home_id == member.home_id,
            RiskOverride.device_id == req.device_id,
            RiskOverride.device_type == req.device_type,
            RiskOverride.action == req.action,
        )
        .first()
    )
    if override is None:
        override = RiskOverride(
            home_id=member.home_id,
            device_id=req.device_id,
            device_type=req.device_type,
            action=req.action,
            risk_level=req.risk_level,
        )
        db.add(override)
    else:
        override.risk_level = req.risk_level
    db.commit()
    db.refresh(override)
    return _override_out(override)


def list_risk_overrides(db: Session, member: HomeMember) -> list[dict]:
    overrides = (
        db.query(RiskOverride)
        .filter(RiskOverride.home_id == member.home_id)
        .order_by(RiskOverride.device_type, RiskOverride.action, RiskOverride.device_id)
        .all()
    )
    return [_override_out(o) for o in overrides]


def delete_risk_override(db: Session, member: HomeMember, override_id: int) -> dict:
    override = db.get(RiskOverride, override_id)
    if override is None:
        raise err(E1003, "risk override not found")
    if override.home_id != member.home_id:
        raise err(E1002, "risk override does not belong to your home")
    db.delete(override)
    db.commit()
    return {"deleted": override_id}


def _override_out(o: RiskOverride) -> dict:
    return {
        "id": o.id,
        "device_id": o.device_id or None,
        "device_type": o.device_type,
        "action": o.action,
        "risk_level": o.risk_level,
        "created_at": o.created_at.isoformat() if o.created_at else None,
    }


# ---------- 危险等级解析（供命令解析与执行共用） ----------

def resolve_risk_level(
    db: Session, home_id: int, device_id: str, device_type: str, action: str, default_level: str
) -> str:
    """解析某设备某动作的最终危险等级。

    优先级：设备级覆盖 > 类型级覆盖 > 服务端默认值。
    """
    override = (
        db.query(RiskOverride)
        .filter(
            RiskOverride.home_id == home_id,
            RiskOverride.device_id == device_id,
            RiskOverride.action == action,
        )
        .first()
    )
    if override is not None:
        return override.risk_level

    override = (
        db.query(RiskOverride)
        .filter(
            RiskOverride.home_id == home_id,
            RiskOverride.device_id == "",
            RiskOverride.device_type == device_type,
            RiskOverride.action == action,
        )
        .first()
    )
    if override is not None:
        return override.risk_level

    return default_level
