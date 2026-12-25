from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.core.response import ok
from app.db import get_db
from app.deps import require_roles
from app.models import HomeMember
from app.schemas.scene import SceneCreateRequest, SceneUpdateRequest
from app.services import scene_service
from app.services.scene_service import SCENE_TEMPLATES

router = APIRouter(prefix="/api/v1/scenes", tags=["场景"])


@router.post(
    "",
    summary="创建场景",
    description=(
        "创建一组设备动作的编排。scene_type 为内置类型（morning/away/home/sleep）且未提供 steps 时，"
        "自动按家庭已有设备填充默认步骤。仅 owner/member。"
    ),
)
def create_scene(
    req: SceneCreateRequest,
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(scene_service.create_scene(db, member, req))


@router.get(
    "",
    summary="查询场景列表",
    description="返回当前家庭全部场景（含步骤）。",
)
def list_scenes(
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(scene_service.list_scenes(db, member))


@router.get(
    "/templates",
    summary="查询内置场景模板",
    description="返回四大内置场景（起床/离家/回家/睡眠）的推荐动作模板。",
)
def list_templates(
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(
        [
            {
                "scene_type": st,
                "label": {"morning": "起床", "away": "离家", "home": "回家", "sleep": "睡眠"}.get(st, st),
                "steps": [{"device_type": t, "action": a, "params": p} for t, a, p in steps],
            }
            for st, steps in SCENE_TEMPLATES.items()
        ]
    )


@router.get(
    "/{scene_id}",
    summary="查询场景详情",
    description="返回单个场景（含步骤）。",
)
def get_scene(
    scene_id: int = Path(description="场景 id"),
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(scene_service.get_scene(db, member, scene_id))


@router.put(
    "/{scene_id}",
    summary="更新场景",
    description="更新场景名称、类型、启停、触发方式或替换全部步骤。仅 owner/member。",
)
def update_scene(
    scene_id: int = Path(description="场景 id"),
    req: SceneUpdateRequest = ...,
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(scene_service.update_scene(db, member, scene_id, req))


@router.delete(
    "/{scene_id}",
    summary="删除场景",
    description="删除场景及其全部步骤。仅 owner/member。",
)
def delete_scene(
    scene_id: int = Path(description="场景 id"),
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(scene_service.delete_scene(db, member, scene_id))


@router.post(
    "/{scene_id}/run",
    summary="运行场景",
    description=(
        "手动触发场景：逐步骤发起动作，低风险直接执行，高风险（L2+）转待确认，全程留痕。仅 owner/member。"
    ),
)
def run_scene(
    scene_id: int = Path(description="场景 id"),
    member: HomeMember = Depends(require_roles("owner", "member")),
    db: Session = Depends(get_db),
):
    return ok(scene_service.run_scene(db, member, scene_id))
