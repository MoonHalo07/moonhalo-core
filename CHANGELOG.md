# 更新日志（Changelog）

本项目遵循[语义化版本](https://semver.org/lang/zh-CN/)规范。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

## [v0.2.0-alpha] - 2026-12-25

### 新增

- **MQTT 适配器**（`app/adapters/mqtt.py`）：通过 MQTT 主题下发控制指令、订阅状态回传，支持测试注入
- **Home Assistant 适配器**（`app/adapters/ha.py`）：通过 HA REST API 读状态、执行动作（`action` → `domain/service` 映射）
- **Redis 状态缓存**（`app/core/redis.py`）：设备状态快速读取，Redis 不可用时优雅降级、不影响主链路
- **设备手动控制接口**（`POST /api/v1/devices/{id}/control`）：绕过 AI 直接经核心控制层执行动作，含能力校验、参数校验、状态回读与缓存写回
- **动作参数校验**（`app/services/validation.py`）：核心控制层与适配器共用的唯一校验实现

### 变更

- 适配器注册表接入 `mqtt` / `ha` 协议
- 新增配置项：`MQTT_HOST` / `MQTT_PORT` / `HA_BASE_URL` / `HA_TOKEN` / `REDIS_URL`
- 依赖新增 `redis`、`paho-mqtt`

## [v0.1.0-alpha] - 2026-12-25

### 新增

- 项目骨架：FastAPI + PostgreSQL + Redis + Mosquitto
- 用户注册 / 登录（JWT），注册时自动创建家庭，用户为 `owner`
- 家庭、成员与角色（`owner` / `member` / `guest`）与设备归属校验
- 设备绑定 / 列表 / 详情 / 状态查询 / 能力查询 5 个接口
- 设备能力声明由服务端按 `device_type` 自动初始化，`risk_level` 不接受客户端输入
- `DeviceAdapter` 抽象接口 + 适配器注册表（按 `protocol` 路由）
- Mock 适配器：空调、灯、窗帘、插座、扫地机 5 类虚拟设备，支持故障注入
- 统一响应结构、统一异常码、`trace_id` 贯穿、JSON 结构化日志
- 全部可调参数集中在 `app/config.py`，零硬编码
