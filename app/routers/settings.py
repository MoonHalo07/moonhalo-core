from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.core.response import ok
from app.db import get_db
from app.deps import require_roles
from app.models import HomeMember
from app.schemas.settings import PreferenceUpsertRequest, RiskOverrideUpsertRequest
from app.services import settings_service

router = APIRouter(prefix="/api/v1/settings", tags=["设置"])


# ---------- 用户喜好档案 ----------

@router.put(
    "/preferences",
    summary="新增 / 覆盖喜好档案项",
    description="按 key 新增或覆盖一条用户喜好档案（存于闸门，供 AI 管家读取分析）。仅 owner/member。",
)
def upsert_preference(
    req: PreferenceUpsertRequest,
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(settings_service.upsert_preference(db, member, req))


@router.get(
    "/preferences",
    summary="查询喜好档案",
    description="返回当前家庭全部喜好档案项。",
)
def list_preferences(
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(settings_service.list_preferences(db, member))


@router.delete(
    "/preferences/{key}",
    summary="删除喜好档案项",
    description="按 key 删除一条喜好档案。仅 owner/member。",
)
def delete_preference(
    key: str = Path(description="偏好键，如 target_temperature"),
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(settings_service.delete_preference(db, member, key))


# ---------- 危险等级覆盖 ----------

@router.put(
    "/risk-overrides",
    summary="新增 / 覆盖危险等级规则",
    description=(
        "设定某设备类型（或单个设备）某动作的危险等级，覆盖服务端默认值。"
        "device_id 留空=按类型整类覆盖；L2 及以上动作执行前需用户确认。仅 owner/member。"
    ),
)
def upsert_risk_override(
    req: RiskOverrideUpsertRequest,
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(settings_service.upsert_risk_override(db, member, req))


@router.get(
    "/risk-overrides",
    summary="查询危险等级规则",
    description="返回当前家庭全部危险等级覆盖规则。",
)
def list_risk_overrides(
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(settings_service.list_risk_overrides(db, member))


@router.delete(
    "/risk-overrides/{override_id}",
    summary="删除危险等级规则",
    description="按 id 删除一条危险等级覆盖规则。仅 owner/member。",
)
def delete_risk_override(
    override_id: int = Path(description="覆盖规则 id"),
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(settings_service.delete_risk_override(db, member, override_id))
