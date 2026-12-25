from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.errors import E1001, E1008, err
from app.core.response import ok
from app.core.security import create_access_token, hash_password, verify_password
from app.db import get_db
from app.models import Home, HomeMember, User
from app.schemas.auth import LoginRequest, RegisterRequest

router = APIRouter(prefix="/api/v1/auth", tags=["认证"])


def _token_payload(user_id: int) -> dict:
    settings = get_settings()
    return {
        "access_token": create_access_token(user_id),
        "token_type": "bearer",
        "expires_in": settings.jwt_expire_seconds,
    }


@router.post(
    "/register",
    summary="用户注册",
    description="注册新用户，自动创建家庭并将用户设为 owner，直接返回访问令牌（access_token）与有效期（expires_in，秒）。",
    responses={
        409: {"description": "E1008 用户名已存在"},
        422: {"description": "E1005 参数校验失败（如用户名过短、密码不足 6 位）"},
    },
)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == req.username).first():
        raise err(E1008, "username already exists")

    user = User(username=req.username, password_hash=hash_password(req.password))
    db.add(user)
    db.flush()

    # 注册即建家庭，用户为 owner
    home = Home(name=f"{req.username} 的家庭")
    db.add(home)
    db.flush()
    db.add(HomeMember(home_id=home.id, user_id=user.id, role="owner"))
    db.commit()

    return ok(_token_payload(user.id))


@router.post(
    "/login",
    summary="用户登录",
    description="校验用户名与密码，返回访问令牌（access_token）、令牌类型（token_type）与有效期（expires_in，秒）。",
    responses={
        401: {"description": "E1001 用户名或密码错误"},
        422: {"description": "E1005 请求体参数校验失败"},
    },
)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == req.username).first()
    if user is None or not verify_password(req.password, user.password_hash):
        raise err(E1001, "invalid username or password")
    return ok(_token_payload(user.id))
