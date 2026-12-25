"""紧急停止：家庭级「断流」开关，冻结 AI 自动操作并取消全部待确认动作。

- 急停激活时：AI 命令解析、场景运行、AI/场景来源的动作请求被拒绝（E1009），
  所有待确认动作置为 cancelled；
- 手动控制（用户自己的手）仍可用，便于抢险恢复；
- 恢复（resume）后一切恢复正常。
"""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.errors import err
from app.models import ActionLog, Home, HomeMember


def is_emergency_stop(db: Session, home_id: int) -> bool:
    home = db.get(Home, home_id)
    return bool(home is not None and home.emergency_stop)


def get_status(db: Session, member: HomeMember) -> dict:
    home = db.get(Home, member.home_id)
    pending = (
        db.query(ActionLog)
        .filter(ActionLog.home_id == member.home_id, ActionLog.status == "requested")
        .count()
    )
    return {"emergency_stop": bool(home.emergency_stop), "pending_actions": pending}


def stop(db: Session, member: HomeMember) -> dict:
    home = db.get(Home, member.home_id)
    home.emergency_stop = True

    # 取消全部待确认动作
    now = datetime.now(timezone.utc)
    pending = (
        db.query(ActionLog)
        .filter(ActionLog.home_id == member.home_id, ActionLog.status == "requested")
        .all()
    )
    for log in pending:
        log.status = "cancelled"
        log.resolved_at = now
    db.commit()
    return {"emergency_stop": True, "cancelled_actions": len(pending)}


def resume(db: Session, member: HomeMember) -> dict:
    home = db.get(Home, member.home_id)
    home.emergency_stop = False
    db.commit()
    return {"emergency_stop": False}
