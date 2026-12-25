from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.response import ok
from app.db import get_db
from app.deps import require_roles
from app.models import HomeMember
from app.services import emergency_service

router = APIRouter(prefix="/api/v1/emergency", tags=["急停"])


@router.get(
    "/status",
    summary="查询急停状态",
    description="返回当前家庭急停状态与待确认动作数量。",
)
def get_status(
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(emergency_service.get_status(db, member))


@router.post(
    "/stop",
    summary="紧急停止（一键断流）",
    description=(
        "激活家庭级急停：冻结 AI 管家 / 场景自动操作，并取消全部待确认动作。"
        "手动控制仍可用。仅 owner。"
    ),
)
def stop(
    member: HomeMember = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    return ok(emergency_service.stop(db, member))


@router.post(
    "/resume",
    summary="恢复（解除急停）",
    description="解除家庭级急停，恢复正常运行。仅 owner。",
)
def resume(
    member: HomeMember = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    return ok(emergency_service.resume(db, member))
