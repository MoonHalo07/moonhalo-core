"""FastAPI 依赖：当前用户、家庭成员身份、角色校验。"""

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import E1001, E1002, E1007, err
from app.core.security import decode_access_token
from app.db import get_db
from app.models import HomeMember, User


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    # 优先标准 Bearer 头；公网预览代理会覆盖 Authorization 头，
    # 此时回退到 ?access_token= 查询参数（仅用于云端演示环境）
    token = None
    authorization = request.headers.get("authorization")
    if authorization and authorization.startswith("Bearer "):
        candidate = authorization[len("Bearer "):]
        if candidate.count(".") == 2:  # 是 JWT 才采用，代理注入的非 JWT 令牌直接跳过
            token = candidate
    if token is None:
        token = request.query_params.get("access_token")
    if not token:
        raise err(E1001, "missing bearer token")
    user_id = decode_access_token(token)
    user = db.get(User, user_id)
    if user is None:
        raise err(E1001, "user not found")
    return user


def get_current_membership(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HomeMember:
    # W1 简化：一个用户一个家庭
    member = db.query(HomeMember).filter(HomeMember.user_id == user.id).first()
    if member is None:
        raise err(E1002, "user has no home membership")
    return member


def require_roles(*roles: str):
    def checker(member: HomeMember = Depends(get_current_membership)) -> HomeMember:
        if member.role not in roles:
            raise err(
                E1007,
                f"role '{member.role}' is not allowed for this operation",
                {"required": list(roles)},
            )
        return member

    return checker
