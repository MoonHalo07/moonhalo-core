# 第三方组件与许可证清单

本项目依赖均为常见开源组件，许可证均允许开源发布与商业使用（psycopg2 为 LGPL，注意动态链接使用方式）。

| 组件 | 用途 | 许可证 | 公开适用性 |
|---|---|---|---|
| FastAPI | Web 框架 | MIT | ✅ |
| Uvicorn | ASGI 服务器 | BSD-3-Clause | ✅ |
| SQLAlchemy | ORM | MIT | ✅ |
| Alembic | 数据库迁移 | MIT | ✅ |
| psycopg2-binary | PostgreSQL 驱动 | LGPL-3.0 | ⚠️ 动态链接可用；如静态分发需评估，可替换为 psycopg 3（同为 LGPL）或 asyncpg（Apache-2.0） |
| PyJWT | JWT 签发/校验 | MIT | ✅ |
| bcrypt | 密码哈希 | Apache-2.0 | ✅ |
| Pydantic / pydantic-settings | 数据校验与配置 | MIT | ✅ |
| pytest | 测试框架 | MIT | ✅ |
| httpx | 测试 HTTP 客户端 | BSD-3-Clause | ✅ |

基础镜像：`python:3.11-slim`（Python PSF）、`postgres:16-alpine`（PostgreSQL License）、`redis:7-alpine`（BSD）、`eclipse-mosquitto:2`（EPL-2.0，仅部署使用不分发修改）。

**结论**：所有依赖均适合公开。唯一需人工确认项为 psycopg2-binary 的 LGPL 使用方式，本项目以独立进程 + 网络连接方式使用 PostgreSQL，不构成衍生作品。
