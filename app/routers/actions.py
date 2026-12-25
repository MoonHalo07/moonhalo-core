from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.response import ok
from app.db import get_db
from app.deps import require_roles
from app.models import HomeMember
from app.schemas.action import ActionCreateRequest
from app.services import action_service

router = APIRouter(prefix="/api/v1/actions", tags=["动作"])


@router.post(
    "",
    summary="发起动作请求",
    description=(
        "发起一个设备动作：低风险（L0/L1）直接执行；高风险（L2+）生成待确认请求，"
        "需用户 confirm 后才执行。每笔动作均写入操作日志。仅 owner/member。"
    ),
)
def create_action(
    req: ActionCreateRequest,
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(
        action_service.create_action(db, member, req.device_id, req.action, req.params, req.source)
    )


@router.get(
    "",
    summary="查询动作请求 / 操作日志",
    description="返回当前家庭的动作请求记录（可按状态过滤），最新在前。",
)
def list_actions(
    status: str | None = Query(default=None, description="按状态过滤：requested / executed / denied / failed"),
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(action_service.list_actions(db, member, status))


@router.post(
    "/{action_id}/confirm",
    summary="确认执行",
    description="确认一条待确认（requested）动作并执行。仅 owner/member。",
)
def confirm_action(
    action_id: int = Path(description="动作请求 id"),
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(action_service.confirm_action(db, member, action_id))


@router.post(
    "/{action_id}/deny",
    summary="拒绝执行",
    description="拒绝一条待确认（requested）动作，不执行。仅 owner/member。",
)
def deny_action(
    action_id: int = Path(description="动作请求 id"),
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(action_service.deny_action(db, member, action_id))


@router.post(
    "/{action_id}/rollback",
    summary="回滚动作",
    description=(
        "撤销一条已执行（executed）的动作：执行反向动作恢复原状。"
        "单向动作（如 return_to_dock）不可回滚。仅 owner/member。"
    ),
)
def rollback_action(
    action_id: int = Path(description="动作请求 id"),
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(action_service.rollback_action(db, member, action_id))
