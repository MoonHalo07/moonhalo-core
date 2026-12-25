"""高危动作推送通知：当动作需用户确认时，主动通知用户。

当前实现为 Webhook（可配置 URL）；未配置时仅记录结构化日志，不阻断主链路。
后续可扩展 APNs / FCM / 短信等通道——通知与主链路解耦，永不因推送失败影响执行。
"""

import httpx

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger("notifier")


def notify_confirmation(
    home_id: int, action_id: int, device_name: str, action: str, risk_level: str
) -> None:
    """通知用户有一条待确认的高危动作。失败静默降级。"""
    settings = get_settings()
    message = f"需确认：{device_name} 请求执行「{action}」（风险等级 {risk_level}）"
    logger.info("confirmation pending home=%s action=%s risk=%s", home_id, action_id, risk_level)

    if not settings.confirmation_webhook_url:
        return
    try:
        httpx.post(
            settings.confirmation_webhook_url,
            json={
                "event": "confirmation_required",
                "home_id": home_id,
                "action_id": action_id,
                "device_name": device_name,
                "action": action,
                "risk_level": risk_level,
                "message": message,
            },
            timeout=5,
        )
    except Exception:
        logger.warning("confirmation webhook notify failed (ignored)")
