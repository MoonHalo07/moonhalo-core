# 贡献指南

感谢你对 smarthome-core 的关注。欢迎通过 Issue、PR 或文档改进参与贡献。

## 参与前须知

- 当前是**开发者预览版（v0.1.0-alpha）**，架构与接口契约仍在演进中；
- 提交前请先阅读 [README.md](README.md) 与 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)；
- 涉及**接口契约、数据库结构、错误码、风险分级**的变更，请先在 Issue 中讨论，避免与维护者方向冲突。

## 开发环境

```bash
cp .env.example .env        # 配置环境变量（生产必须替换 JWT_SECRET）
docker compose up -d --build
docker compose exec app alembic upgrade head
```

## 代码规范

- 后端为 Python 3.11 + FastAPI，保持 `routers / services / models / schemas / adapters / core` 分层；
- 新增设备协议请实现 `app/adapters/base.py` 的 `DeviceAdapter` 并在 `app/services/adapter_registry.py` 注册（详见 README「设备适配器开发说明」）；
- `risk_level` 为服务端安全属性，只能由服务端定义，禁止客户端/适配器覆盖；
- 所有可调参数进 `app/config.py`，禁止硬编码；
- 密钥、Token 只存环境变量，禁止写入代码。

## 测试要求

```bash
python3 -m pytest tests/ -v
```

- 新功能必须附带对应单元测试；
- 不得删除或弱化现有测试断言；
- 涉及契约变更的 PR，需同步更新 `tests/` 与文档。

## 提交规范

- 一个 PR 只做一件事，标题简洁描述改动；
- 提交信息建议格式：`<type>: <简述>`（如 `feat: 新增 XX 适配器`、`fix: 修复 XX`、`docs: 更新 XX`）；
- PR 描述需说明：改动原因、影响范围、验证方式。

## 安全红线

- 请勿提交任何真实密钥、Token、分享码、服务器地址、客户数据；
- 请勿提交厂商私有协议或商业授权逻辑；
- 发现安全问题请勿公开提交，请通过私密渠道联系维护者。
