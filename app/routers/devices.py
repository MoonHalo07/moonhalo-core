from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.response import ok
from app.db import get_db
from app.deps import get_current_membership, require_roles
from app.models import HomeMember
from app.schemas.device import DeviceBindRequest, DeviceControlRequest
from app.services import device_service

router = APIRouter(prefix="/api/v1/devices", tags=["设备"])

_DEVICE_ID = Path(description="设备 ID（由服务端在绑定时生成，如 ac_a1b2c3d4）")
_COMMON_ERRORS = {
    401: {"description": "E1001 未认证或令牌过期"},
    403: {"description": "E1002 设备不属于当前用户家庭（越权）"},
    404: {"description": "E1003 设备不存在"},
}


@router.post(
    "",
    summary="绑定设备",
    description=(
        "绑定设备（仅 owner/member）。device_id 由服务端生成，能力声明与风险等级（risk_level）"
        "按设备类型自动初始化，客户端不可指定。返回设备信息与能力列表。"
    ),
    responses={
        401: {"description": "E1001 未认证或令牌过期"},
        403: {"description": "E1007 角色权限不足（guest 不可绑定）"},
        422: {"description": "E1005 参数校验失败或协议不支持（支持 mock / mqtt / ha）"},
    },
)
def bind_device(
    req: DeviceBindRequest,
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(device_service.bind_device(db, member, req))


@router.get(
    "",
    summary="查询设备列表",
    description="返回当前家庭下的设备列表，支持按设备类型和在线状态过滤。",
    responses={401: {"description": "E1001 未认证或令牌过期"}},
)
def list_devices(
    device_type: str | None = Query(
        default=None, description="按设备类型过滤：ac 空调 / light 灯 / curtain 窗帘 / plug 插座 / vacuum 扫地机"
    ),
    online: bool | None = Query(default=None, description="按在线状态过滤：true 在线 / false 离线"),
    member: HomeMember = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    return ok(device_service.list_devices(db, member, device_type, online))


@router.get(
    "/{device_id}",
    summary="查询设备详情",
    description="返回设备名称、类型、协议、在线状态、needs_attention 标记与创建时间。",
    responses=_COMMON_ERRORS,
)
def device_detail(
    device_id: str = _DEVICE_ID,
    member: HomeMember = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    return ok(device_service.get_device_detail(db, member, device_id))


@router.get(
    "/{device_id}/state",
    summary="查询设备状态",
    description=(
        "默认实时查询设备状态并写回缓存；`cached=true` 时允许返回缓存数据，"
        "响应中标记 `stale=true`。响应字段：state 设备状态、cached 是否缓存、"
        "stale 是否过期数据、updated_at 状态更新时间。"
    ),
    responses={
        **_COMMON_ERRORS,
        503: {"description": "E1006 设备离线（实时查询时）"},
    },
)
def device_state(
    device_id: str = _DEVICE_ID,
    cached: bool = Query(default=False, description="true 时允许返回缓存并标记 stale=true；默认实时查询"),
    member: HomeMember = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    return ok(device_service.get_state(db, member, device_id, cached))


@router.get(
    "/{device_id}/capabilities",
    summary="查询设备能力",
    description=(
        "返回设备支持的动作列表：action 动作名、params_schema 参数约束（类型/范围/枚举）、"
        "risk_level 风险等级（L0–L3，由服务端定义，客户端不可修改）。"
    ),
    responses=_COMMON_ERRORS,
)
def device_capabilities(
    device_id: str = _DEVICE_ID,
    member: HomeMember = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    return ok(device_service.get_capabilities(db, member, device_id))


@router.post(
    "/{device_id}/control",
    summary="手动控制设备",
    description=(
        "直接执行设备动作（绕过 AI，仅 owner/member）。"
        "action 须在设备能力声明内，params 须符合 params_schema。"
        "执行成功后回读设备状态并写回缓存。"
    ),
    responses={
        **_COMMON_ERRORS,
        403: {"description": "E1002 越权 / E1007 角色权限不足（guest 不可控制）"},
        422: {"description": "E1005 动作不支持或参数校验失败"},
        500: {"description": "E5001 设备执行失败（含 fail_reason）"},
        503: {"description": "E1006 设备离线"},
    },
)
def control_device(
    req: DeviceControlRequest,
    device_id: str = _DEVICE_ID,
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(device_service.control_device(db, member, device_id, req.action, req.params))
