import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.config import get_settings
from app.core.errors import AppError
from app.core.logging import get_logger, setup_logging, trace_id_var
from app.core.response import ok
from app.routers import actions, auth, command, devices, emergency, scenes, settings, users

setup_logging()
logger = get_logger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = None
    if get_settings().scene_scheduler_enabled:
        from app.services.scheduler import SceneScheduler

        scheduler = SceneScheduler()
        scheduler.start()
    yield
    if scheduler is not None:
        scheduler.stop()

app = FastAPI(
    title="智能家居控制底座 API",
    version="0.6.0",
    description=(
        "模型无关、设备无关的智能家居控制底座（开发者预览）。\n\n"
        "**统一成功响应**：`{\"code\": 0, \"trace_id\": \"tr_xxx\", \"data\": {...}}`；\n\n"
        "**统一错误响应**：`{\"code\": \"E1xxx\", \"trace_id\": \"tr_xxx\", \"message\": \"...\", \"detail\": {...}}`。\n\n"
        "所有响应均携带 `X-Trace-Id` 响应头，用于全链路排障。\n\n"
        "**认证方式**：除注册、登录、健康检查外，其余接口需携带 `Authorization: Bearer <token>`；"
        "公网预览代理环境下可改用 `?access_token=<token>` 查询参数。\n\n"
        "**常见错误码**：E1001 未认证 / E1002 跨家庭越权 / E1003 资源不存在 / "
        "E1005 参数校验失败 / E1006 设备离线 / E1007 角色权限不足 / E1008 资源冲突 / E5000 内部错误。"
    ),
    openapi_tags=[
        {"name": "认证", "description": "用户注册、登录与访问令牌签发"},
        {"name": "用户", "description": "当前用户信息查询"},
        {"name": "设备", "description": "设备绑定、列表、详情、状态与能力查询、手动控制"},
        {"name": "设置", "description": "用户喜好档案与危险等级覆盖"},
        {"name": "命令", "description": "自然语言命令解析（AI 管家）"},
        {"name": "动作", "description": "动作请求、风险确认与操作日志"},
        {"name": "场景", "description": "四大场景编排与定时调度"},
        {"name": "急停", "description": "紧急停止、恢复与状态查询"},
    ],
    lifespan=lifespan,
)

# 开发期放开跨域，供手机浏览器/后续前端直接调用；生产环境应收敛为白名单域名
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def trace_middleware(request: Request, call_next):
    trace_id = "tr_" + uuid.uuid4().hex[:12]
    trace_id_var.set(trace_id)
    logger.info("request %s %s", request.method, request.url.path)
    response = await call_next(request)
    response.headers["X-Trace-Id"] = trace_id
    logger.info("response %s %s -> %s", request.method, request.url.path, response.status_code)
    return response


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    trace_id = trace_id_var.get()
    logger.warning("app_error %s %s: %s", exc.code, request.url.path, exc.message)
    return JSONResponse(
        status_code=exc.http_status,
        headers={"X-Trace-Id": trace_id},
        content={
            "code": exc.code,
            "trace_id": trace_id,
            "message": exc.message,
            "detail": exc.detail,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    trace_id = trace_id_var.get()
    return JSONResponse(
        status_code=422,
        headers={"X-Trace-Id": trace_id},
        content={
            "code": "E1005",
            "trace_id": trace_id,
            "message": "request validation failed",
            "detail": {"errors": jsonable_encoder(exc.errors())[:5]},
        },
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    trace_id = trace_id_var.get()
    logger.exception("unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        headers={"X-Trace-Id": trace_id},
        content={"code": "E5000", "trace_id": trace_id, "message": "internal error", "detail": {}},
    )


app.include_router(auth.router)
app.include_router(users.router)
app.include_router(devices.router)
app.include_router(settings.router)
app.include_router(command.router)
app.include_router(actions.router)
app.include_router(scenes.router)
app.include_router(emergency.router)


@app.get("/health", summary="健康检查", description="服务存活探针，无需认证。")
def health():
    return ok({"status": "ok"})


# 网页管理端（单页应用）：挂载在最后，作为 API 之外的兜底路由
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
if WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

