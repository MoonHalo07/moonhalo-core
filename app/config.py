"""集中配置：所有冻结参数的唯一来源，代码内禁止硬编码。"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "smarthome-core"

    # 基础
    database_url: str = "postgresql+psycopg2://smarthome:smarthome@localhost:5432/smarthome"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "dev-only-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_seconds: int = 86400

    # 设备接入（W2）
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    ha_base_url: str = ""
    ha_token: str = ""

    # AI 接入（W3，OpenAI 兼容）
    model_base_url: str = ""
    model_api_key: str = ""
    model_name: str = "deepseek-chat"

    # 场景调度（W4）
    scene_scheduler_enabled: bool = True
    scene_scheduler_interval_seconds: int = 60

    # 高危动作推送（W5）
    confirmation_webhook_url: str = ""

    # 冻结参数（W1 确认值）
    confirm_timeout_seconds: int = 60
    device_exec_timeout_seconds: int = 5
    readback_delay_ms: int = 500
    readback_window_seconds: int = 10
    max_retry: int = 3
    retry_backoff_seconds: str = "1,2,4"
    device_queue_timeout_seconds: int = 30
    model_timeout_seconds: int = 10
    model_failover_threshold: int = 3
    idempotency_window_seconds: int = 30

    @property
    def retry_backoff_list(self) -> list[int]:
        return [int(x.strip()) for x in self.retry_backoff_seconds.split(",") if x.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
