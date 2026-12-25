from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    """注册请求体。"""

    username: str = Field(min_length=3, max_length=32, description="用户名，3–32 个字符，全局唯一")
    password: str = Field(min_length=6, max_length=128, description="密码，6–128 个字符，服务端 bcrypt 加密存储")


class LoginRequest(BaseModel):
    """登录请求体。"""

    username: str = Field(description="注册时的用户名")
    password: str = Field(description="注册时的密码")
