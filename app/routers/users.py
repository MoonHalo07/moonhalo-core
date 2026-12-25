from fastapi import APIRouter, Depends

from app.core.response import ok
from app.deps import get_current_membership
from app.models import HomeMember

router = APIRouter(prefix="/api/v1/users", tags=["用户"])


@router.get(
    "/me",
    summary="获取当前用户",
    description="返回当前登录用户的用户 ID（user_id）、所属家庭 ID（home_id）与角色（role：owner/member/guest）。",
    responses={401: {"description": "E1001 未认证或令牌过期"}},
)
def get_me(member: HomeMember = Depends(get_current_membership)):
    return ok(
        {
            "user_id": member.user_id,
            "home_id": member.home_id,
            "role": member.role,
        }
    )
