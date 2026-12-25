# 智能家居控制底座（smarthome-core）

> **AI butler + safety gate** — AI serves your home proactively, but every high-risk action is intercepted and handed back to you.

一个**模型无关、设备无关**的 AI 智能家居控制底座。模型只负责理解、规划和生成执行建议；核心控制层负责设备连接、权限校验、风险分级、用户确认、执行、日志、回滚和紧急停止。

> ⚠️ **当前版本为开发者预览版（v0.6.0-alpha）**，已接入 MQTT / Home Assistant 适配器、AI 管家命令解析、风险确认流、四大场景、紧急停止、动作回滚与**网页管理端**（手机浏览器可直接操作），但仍属开发验证阶段，**不建议在生产环境或真实家庭中部署**。

---

## 1. 项目定位

把「AI 大模型」与「真实设备控制」彻底解耦：

- **模型无关**：可接入 DeepSeek、GPT、Grok 等任意 OpenAI 兼容模型，通过统一工具调用协议协作；
- **设备无关**：空调、灯、窗帘、插座、扫地机等设备通过统一适配器接口接入（红外 / MQTT / Matter / Home Assistant / 厂商 API）；
- **安全优先**：模型**永远拿不到设备执行权限**，只能生成结构化动作请求，经服务端风险分级、权限校验、确认、回滚、急停等安全层后才可能触达设备。

核心原则：**模型负责思考，控制层负责兜底。**

> In plain words: **AI is the "butler"** (reads weather, time and your preferences, then proposes); **the core is the "gate"** (low-risk auto-runs, high-risk asks you first). We don't compete with AI on intelligence — we only draw the boundary and hand decisions back to you.

---

## 2. 当前能力

- 用户注册 / 登录（JWT 认证），注册时自动创建家庭，用户为 `owner`
- 家庭、成员与角色（`owner` / `member` / `guest`）与设备归属校验
- 设备绑定、列表、详情、状态查询、能力查询、手动控制 6 个接口
- 设备能力声明由**服务端**按 `device_type` 自动初始化，`risk_level` 不接受客户端输入
- `DeviceAdapter` 抽象接口 + 适配器注册表，按 `protocol` 路由，已接入 `mock` / `mqtt` / `ha`
- **Mock 适配器**：内置空调、灯、窗帘、插座、扫地机 5 类虚拟设备，支持故障注入（离线 / 执行超时 / 执行失败 / 状态不一致）
- **MQTT 适配器**：通过 MQTT 主题下发指令、订阅状态回传
- **Home Assistant 适配器**：通过 HA REST API 读状态、执行动作
- **Redis 状态缓存**：设备状态快速读取，Redis 不可用时优雅降级
- **设备手动控制**：`POST /api/v1/devices/{id}/control`，含能力校验、参数校验、状态回读
- **用户喜好档案**：温度偏好、打扫频率等存于闸门，供 AI 管家读取分析
- **危险等级覆盖**：用户自定义某设备/类型某动作的危险等级，覆盖服务端默认
- **AI 管家命令解析**：`POST /api/v1/command`，自然语言 → 结构化动作（OpenAI 兼容模型 + 工具调用）
- **风险确认流**：`POST /api/v1/actions` + confirm/deny，低风险直接执行，高风险（L2+）待用户确认
- **操作日志**：每笔动作全程留痕（谁发起、谁确认、结果）
- **四大场景编排**：起床 / 离家 / 回家 / 睡眠，创建时按内置模板自动匹配设备填充，运行逐步骤走风险确认流
- **定时调度**：`trigger=schedule` 的场景到点自动执行
- **紧急停止**：家庭级「一键断流」，冻结 AI / 场景自动操作并取消待确认动作（手动控制仍可用）
- **动作回滚**：撤销已执行动作，反向恢复原状（单向动作不可回滚）
- **高危推送**：需确认时主动通知（Webhook），失败静默降级
- **网页管理端**：移动优先的单页应用，手机浏览器直接操作——注册登录、设备控制、AI 管家对话、高危确认、场景运行、急停回滚、喜好与危险等级设置
- `trace_id` 贯穿请求、统一响应结构、统一异常码、JSON 结构化日志
- 全部可调参数集中在 `app/config.py`，零硬编码

## 3. 未完成能力（规划中，后续）

以下能力已设计但**尚未实现**，仅作路线图参考：

- 多模型配置、路由与故障切换
- 重试、幂等、人工接管（部分已在配置项预留）
- 断网降级、适配器统一异步化与基类默认超时 / 幂等 / 并发锁实现
- 原生 APP 用户端（当前为网页端，可先用手机浏览器使用）

---

## 4. 快速启动（Docker Compose）

前置依赖：Docker + Docker Compose。

```bash
# 1. 克隆后进入项目目录
cd smarthome-core

# 2. 准备环境变量（.env 已被 .gitignore 忽略，不会入库）
cp .env.example .env
#    按需修改 .env 中的 JWT_SECRET（生产必须替换为强随机值）

# 3. 启动（app 启动前自动执行数据库迁移）
docker compose up -d --build

# 4. 查看服务状态
docker compose ps

# 5. 验证健康检查
curl http://localhost:8000/health
# 期望：{"code":0,"trace_id":"tr_...","data":{"status":"ok"}}

# 6. 打开 Swagger 文档
#    http://localhost:8000/docs

# 7. 打开网页管理端（手机/电脑浏览器均可）
#    http://localhost:8000/
```

服务拓扑：`app`(FastAPI, 8000) + `postgres:16`(5432) + `redis:7`(6379) + `eclipse-mosquitto:2`(1883)。

## 5. 环境变量

所有配置项都可通过环境变量覆盖，默认值见 `app/config.py`。常用项：

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg2://smarthome:smarthome@localhost:5432/smarthome` | PostgreSQL 连接串 |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis 连接串（W2 使用） |
| `JWT_SECRET` | `dev-only-secret-change-me` | JWT 签名密钥，**生产必须替换** |
| `JWT_EXPIRE_SECONDS` | `86400` | Token 有效期（秒） |
| `CONFIRM_TIMEOUT_SECONDS` | `60` | L2 确认超时（W2） |
| `DEVICE_EXEC_TIMEOUT_SECONDS` | `5` | 设备执行超时（W2） |
| `READBACK_DELAY_MS` | `500` | 回读延迟（W2） |
| `READBACK_WINDOW_SECONDS` | `10` | 回读窗口（W2） |
| `MAX_RETRY` | `3` | 失败重试次数（W2） |
| `RETRY_BACKOFF_SECONDS` | `1,2,4` | 重试退避（W2） |
| `DEVICE_QUEUE_TIMEOUT_SECONDS` | `30` | 同设备排队上限（W2） |
| `MODEL_TIMEOUT_SECONDS` | `10` | 模型超时（W2） |
| `MODEL_FAILOVER_THRESHOLD` | `3` | 模型连续失败切换阈值（W2） |
| `IDEMPOTENCY_WINDOW_SECONDS` | `30` | 幂等窗口（W2） |
| `MODEL_BASE_URL` | 空 | AI 模型 API 地址（OpenAI 兼容，留空不启用模型） |
| `MODEL_API_KEY` | 空 | AI 模型 API 密钥 |
| `MODEL_NAME` | `deepseek-chat` | 模型名 |
| `SCENE_SCHEDULER_ENABLED` | `true` | 是否启用定时场景后台调度 |
| `SCENE_SCHEDULER_INTERVAL_SECONDS` | `60` | 调度器检查周期（秒） |
| `CONFIRMATION_WEBHOOK_URL` | 空 | 高危动作待确认时的 Webhook 通知地址（留空仅记日志） |

> 其中 `REDIS_URL`、`MQTT_HOST`、`MQTT_PORT`、`HA_BASE_URL`、`HA_TOKEN`、`MODEL_BASE_URL`、`MODEL_API_KEY`、`MODEL_NAME`、`SCENE_SCHEDULER_ENABLED`、`SCENE_SCHEDULER_INTERVAL_SECONDS`、`CONFIRMATION_WEBHOOK_URL` 已在当前版本生效；其余参数为后续模块（重试、幂等、人工接管等）预留。

## 6. 数据库迁移（Alembic）

迁移文件在 `alembic/versions/`，支持 `upgrade` 与 `downgrade` 双向执行。

```bash
# 在容器内执行
docker compose exec app alembic upgrade head      # 升级到最新
docker compose exec app alembic downgrade base    # 回滚到空库
docker compose exec app alembic current           # 查看当前版本
```

当前已建 10 张表：`users`、`homes`、`home_members`、`devices`、`device_capabilities`、`home_preferences`、`risk_overrides`、`action_logs`、`scenes`、`scene_steps`。

## 7. 测试方法

测试使用独立的 SQLite 内存库，每个用例独立重建，不污染真实数据。

```bash
python3 -m pytest tests/ -v
```

> 说明：如运行环境的 pytest 因第三方插件冲突报错，可用 `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest tests/` 禁用插件自动加载（项目本身不依赖任何 pytest 插件）。

## 8. 演示脚本

`scripts/demo.sh` 用 curl 演示完整闭环（需先启动服务，且要求空数据库）：

```bash
bash scripts/demo.sh
# 可用环境变量覆盖演示账号：
#   DEMO_USER / DEMO_PASSWORD / DEMO_USER2 / BASE_URL
```

覆盖：健康检查 → 注册 → 登录 → 绑定 5 类设备 → 列表 → 能力 → 实时/缓存状态 → 手动控制（含非法参数 E1005）→ 离线设备（E1006）→ 越权访问（E1002）→ 不支持协议（E1005）。

## 9. API 文档

启动后访问 `http://localhost:8000/docs`（Swagger UI）或 `http://localhost:8000/openapi.json`。

当前接口一览：

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| POST | `/api/v1/auth/register` | 用户注册（自动创建家庭，owner） |
| POST | `/api/v1/auth/login` | 用户登录 |
| GET | `/api/v1/users/me` | 获取当前用户与家庭角色 |
| POST | `/api/v1/devices` | 绑定设备（device_id 由服务端生成） |
| GET | `/api/v1/devices` | 设备列表（支持 type/online 过滤） |
| GET | `/api/v1/devices/{device_id}` | 设备详情 |
| GET | `/api/v1/devices/{device_id}/state` | 状态查询（默认实时，`?cached=true` 返回缓存并标记 stale） |
| GET | `/api/v1/devices/{device_id}/capabilities` | 能力声明 |
| POST | `/api/v1/devices/{device_id}/control` | 手动控制（owner/member，绕过 AI） |
| PUT | `/api/v1/settings/preferences` | 新增 / 覆盖喜好档案项 |
| GET | `/api/v1/settings/preferences` | 查询喜好档案 |
| DELETE | `/api/v1/settings/preferences/{key}` | 删除喜好档案项 |
| PUT | `/api/v1/settings/risk-overrides` | 新增 / 覆盖危险等级规则 |
| GET | `/api/v1/settings/risk-overrides` | 查询危险等级规则 |
| DELETE | `/api/v1/settings/risk-overrides/{id}` | 删除危险等级规则 |
| POST | `/api/v1/command` | 自然语言命令解析（AI 管家） |
| POST | `/api/v1/actions` | 发起动作（低风险直接执行，高风险待确认） |
| GET | `/api/v1/actions` | 操作日志 / 动作请求列表 |
| POST | `/api/v1/actions/{id}/confirm` | 确认执行 |
| POST | `/api/v1/actions/{id}/deny` | 拒绝执行 |
| POST | `/api/v1/actions/{id}/rollback` | 回滚已执行动作 |
| POST | `/api/v1/scenes` | 创建场景（内置类型自动填充步骤） |
| GET | `/api/v1/scenes` | 场景列表 |
| GET | `/api/v1/scenes/templates` | 内置四大场景模板 |
| GET | `/api/v1/scenes/{id}` | 场景详情 |
| PUT | `/api/v1/scenes/{id}` | 更新场景 |
| DELETE | `/api/v1/scenes/{id}` | 删除场景 |
| POST | `/api/v1/scenes/{id}/run` | 运行场景 |
| GET | `/api/v1/emergency/status` | 急停状态查询 |
| POST | `/api/v1/emergency/stop` | 紧急停止（一键断流，owner） |
| POST | `/api/v1/emergency/resume` | 恢复（解除急停，owner） |

统一响应结构：成功 `{"code":0,"trace_id":"tr_xxx","data":{...}}`；失败 `{"code":"E1xxx","trace_id":"tr_xxx","message":"...","detail":{...}}`。所有响应头携带 `X-Trace-Id`。

## 10. 设备适配器开发说明

新增设备协议**无需修改核心代码**，只需两步：

**第 1 步：实现适配器**，继承 `app/adapters/base.py` 中的 `DeviceAdapter`：

```python
from app.adapters.base import DeviceAdapter, ExecResult

class MyAdapter(DeviceAdapter):
    protocol = "my_protocol"   # 与绑定设备时的 protocol 字段对应

    def get_state(self, device) -> dict:
        ...                     # 实时查询，离线时抛 DeviceOfflineError

    def execute(self, device, action: str, params: dict) -> ExecResult:
        ...                     # 执行动作，返回 ExecResult(success, reason)

    def capabilities(self, device_type: str) -> list[dict]:
        ...                     # 返回 [{action, params_schema, risk_level}, ...]
```

**第 2 步：注册到注册表** `app/services/adapter_registry.py`：

```python
registry.register(MyAdapter())
```

要点：
- 核心控制层只面向 `DeviceAdapter` 抽象，不感知具体协议；
- `risk_level` 是**服务端安全属性**，适配器/客户端都不得越过它；5 类内置设备的能力声明集中在 `app/services/capability_defaults.py`；
- 适配器需自行处理超时、幂等与并发锁（当前 mqtt / ha 为同步实现，统一异步化与基类默认实现将在后续版本提供）。

## 11. 已知限制

- Mock 设备状态存于进程内存，服务重启后重置；
- MQTT / HA 适配器为**同步**实现，真实设备端到端尚未联调，接入真实网关时需改为异步；
- MQTT 状态回传依赖 `topic_prefix` 末段与 `device_id` 一致的约定，真实网关接入时需再核对；
- 定时场景按服务器本地时间的 `HH:MM` 分钟级触发，不支持时区/星期等复杂规则；
- 高危推送当前为 Webhook + 结构化日志，未内置 APNs / FCM 等移动推送通道；
- 无多模型路由 / 故障切换、无自动重试 / 幂等（均属后续版本）；
- 测试依赖 SQLite 内存库，与生产 PostgreSQL 行为存在少量差异（如约束时机）。

## 12. 路线图

| 阶段 | 内容 |
|---|---|
| v0.1.0-alpha | 项目骨架 + 认证/家庭/权限 + 设备模型与 Mock 适配器（已完成） |
| v0.2.0-alpha | MQTT / Home Assistant 适配器 + Redis 状态缓存 + 手动控制接口（已完成） |
| v0.3.0-alpha | 喜好档案 + 危险等级覆盖 + AI 命令解析 + 风险确认流 + 操作日志（已完成） |
| v0.4.0-alpha | 四大场景编排 + 定时调度（已完成） |
| v0.5.0-alpha | 紧急停止 + 动作回滚 + 高危推送（已完成） |
| v0.6.0-alpha | 网页管理端（手机浏览器可操作全流程）（当前） |
| 后续 | 原生 APP / 多模型路由 / 重试幂等 / 断网降级 / 插件化 / 商业授权 |

## 13. 开源范围

当前版本公开基础框架、认证、权限、设备模型、Mock / MQTT / Home Assistant 适配器、喜好档案、危险等级、AI 命令解析、风险确认流、四大场景、紧急停止、动作回滚、网页管理端、测试和文档。真实厂商协议、商业模块、客户数据、密钥和部署信息不在本仓库中。

## 14. 许可证

本项目采用 [Apache License 2.0](LICENSE)。第三方组件许可证见 [docs/third-party-notices.md](docs/third-party-notices.md)。
