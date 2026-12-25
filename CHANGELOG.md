# 更新日志（Changelog）

本项目遵循[语义化版本](https://semver.org/lang/zh-CN/)规范。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

## [v0.6.0-alpha] - 2026-12-25

### 新增

- **网页管理端**（`web/` 目录 + 静态挂载）：移动优先的单页应用（原生 HTML/CSS/JS，无框架），用户用手机浏览器即可完整体验
  - 注册 / 登录，注册即自动建家庭
  - 设备列表与手动控制（开关 / 调温 / 亮度 / 窗帘位置 / 扫地机）
  - AI 管家自然语言对话：解析 → 低风险自动执行 / 高危转待确认
  - 高危动作确认 / 拒绝，操作记录与一键回滚
  - 四大场景一键运行与新建（起床 / 离家 / 回家 / 睡眠）
  - 紧急停止（一键断流）与恢复
  - 绑定设备、喜好档案与危险等级设置
- 网页端回归测试（`tests/test_web.py`）：静态页面可访问，且不遮蔽 API 路由

### 变更

- `app/main.py` 末尾挂载 `web/` 静态目录作为 API 之外的兜底路由，`/health` 与 `/api/v1/*` 不受影响

## [v0.5.0-alpha] - 2026-12-25

### 新增

- **紧急停止**（`POST /api/v1/emergency/stop` / `resume` / `status`）：家庭级「一键断流」，冻结 AI 管家 / 场景自动操作并取消全部待确认动作；手动控制仍可用
- **动作回滚**（`POST /api/v1/actions/{id}/rollback`）：撤销已执行动作，执行反向动作恢复原状（开关类直接反向，参数类从执行前状态快照恢复；单向动作不可回滚）
- **高危动作推送**（`app/services/notifier.py`）：需用户确认时主动通知（Webhook，可配置），失败静默降级不阻断主链路

### 变更

- `homes` 表新增 `emergency_stop` 字段；`action_logs` 表新增回滚相关字段（`state_before` / `rollback_action` / `rollback_params` / `rolled_back` / `rolled_back_at`）
- 新增错误码 `E1009`（紧急停止已激活）
- 动作来源扩展 `scene` / `rollback`
- 新增配置项：`SCENE_SCHEDULER_ENABLED` / `SCENE_SCHEDULER_INTERVAL_SECONDS` / `CONFIRMATION_WEBHOOK_URL`

## [v0.4.0-alpha] - 2026-12-25

### 新增

- **四大场景编排**（`scenes` / `scene_steps` 表 + 接口）：起床 / 离家 / 回家 / 睡眠，创建时可按内置模板自动匹配家庭设备填充步骤
- **场景运行**（`POST /api/v1/scenes/{id}/run`）：逐步骤发起动作，低风险直接执行，高风险转待确认，全程留痕
- **定时调度**（`app/services/scheduler.py`）：`trigger=schedule` 的场景到点自动执行，后台线程每分钟检查

### 变更

- 动作来源扩展 `scene`
- 新增配置项：`SCENE_SCHEDULER_ENABLED` / `SCENE_SCHEDULER_INTERVAL_SECONDS`

## [v0.3.0-alpha] - 2026-12-25

### 新增

- **用户喜好档案**（`home_preferences` 表 + 接口）：温度偏好、打扫频率等，存于闸门供 AI 管家读取分析
- **危险等级覆盖**（`risk_overrides` 表 + 接口）：用户自定义某设备/类型某动作的危险等级，覆盖服务端默认
- **操作日志**（`action_logs` 表）：每笔动作全程留痕（谁发起、谁确认、结果）
- **AI 管家命令解析**（`POST /api/v1/command`）：OpenAI 兼容模型 + 工具调用，自然语言 → 结构化动作
- **风险确认流**（`POST /api/v1/actions` + confirm/deny）：低风险直接执行，高风险（L2+）待用户确认

### 变更

- 危险等级生效规则：设备级覆盖 > 类型级覆盖 > 服务端默认
- 新增配置项：`MODEL_BASE_URL` / `MODEL_API_KEY` / `MODEL_NAME`
- `execute_action` 抽为公共执行函数，供手动控制与确认流复用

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
