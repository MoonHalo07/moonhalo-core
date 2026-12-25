from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.response import ok
from app.db import get_db
from app.deps import require_roles
from app.models import HomeMember
from app.schemas.command import CommandRequest
from app.services import command_service

router = APIRouter(prefix="/api/v1", tags=["命令"])


@router.post(
    "/command",
    summary="自然语言命令解析",
    description=(
        "AI 管家理解自然语言指令，解析为结构化动作请求（本接口仅解析、不执行）。"
        "解析结果含最终危险等级 risk_level 与是否需要用户确认 requires_confirmation（L2 及以上为 true）。"
        "仅 owner/member。"
    ),
)
def parse_command(
    req: CommandRequest,
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(command_service.process_command(db, member, req.text))
