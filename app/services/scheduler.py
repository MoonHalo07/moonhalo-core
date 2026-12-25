"""场景定时调度器：后台线程每分钟检查到点的定时场景并执行。

仅执行 trigger=schedule 且 enabled 且 schedule_time 命中当前 HH:MM 的场景。
线程为 daemon，随进程退出；每个 tick 独立 DB session，异常不中断循环。
"""

import threading
from datetime import datetime

from app.config import get_settings
from app.core.logging import get_logger
from app.db import SessionLocal
from app.models import HomeMember
from app.services import scene_service

logger = get_logger("scheduler")


class SceneScheduler:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._loop, name="scene-scheduler", daemon=True)
        self._thread.start()
        logger.info("scene scheduler started")

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        interval = max(self._settings.scene_scheduler_interval_seconds, 5)
        while not self._stop.wait(interval):
            self._tick()

    def _tick(self) -> None:
        db = SessionLocal()
        try:
            now = datetime.now()
            for scene in scene_service.get_due_scenes(db, now):
                self._run_scene(db, scene)
        except Exception:
            logger.exception("scene scheduler tick failed")
        finally:
            db.close()

    def _run_scene(self, db, scene: dict) -> None:
        try:
            member = (
                db.query(HomeMember)
                .filter(HomeMember.home_id == scene["home_id"], HomeMember.role == "owner")
                .first()
            )
            if member is None:
                return
            result = scene_service.run_scene(db, member, scene["id"])
            logger.info("scheduled scene %s ran: %s", scene["id"], result)
        except Exception:
            logger.exception("scheduled scene %s failed", scene["id"])
