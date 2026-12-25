# Smart Home Control Core (smarthome-core)

> **AI butler + safety gate** — AI serves your home proactively, but every high-risk action is intercepted and handed back to you.

A **model-agnostic, device-agnostic** AI smart home control core. Models only understand, plan, and generate execution suggestions; the core control layer handles device connection, permission checks, risk grading, user confirmation, execution, logging, rollback, and emergency stop.

> ⚠️ **Current version is a developer preview (v0.6.0-alpha).** It ships MQTT / Home Assistant adapters, AI butler command parsing, a risk confirmation flow, four preset scenes, emergency stop, action rollback, and a **web console** (usable from a mobile browser). It is still under active development — **not recommended for production or real homes.**

---

## 1. What It Is

Decouples "AI large models" from "real device control":

- **Model-agnostic**: works with any OpenAI-compatible model (DeepSeek, GPT, Grok, etc.) through a unified tool-calling protocol;
- **Device-agnostic**: air conditioners, lights, curtains, plugs, robot vacuums, etc. connect through a unified adapter interface (IR / MQTT / Matter / Home Assistant / vendor APIs);
- **Safety-first**: models **never get device execution permission** — they only produce structured action requests, which pass through server-side risk grading, permission checks, confirmation, rollback, and emergency stop before ever reaching a device.

Core principle: **models do the thinking, the control layer does the guarding.**

> In plain words: **AI is the "butler"** (reads weather, time and your preferences, then proposes); **the core is the "gate"** (low-risk auto-runs, high-risk asks you first). We don't compete with AI on intelligence — we only draw the boundary and hand decisions back to you.

---

## 2. Current Capabilities

- User registration / login (JWT); a home is auto-created at registration with the user as `owner`
- Homes, members and roles (`owner` / `member` / `guest`) with device ownership checks
- 6 device endpoints: bind, list, detail, state, capabilities, manual control
- Device capabilities are auto-initialized **server-side** from `device_type`; `risk_level` is never accepted from the client
- `DeviceAdapter` abstract interface + adapter registry, routed by `protocol`; `mock` / `mqtt` / `ha` are implemented
- **Mock adapter**: 5 built-in virtual devices (AC, light, curtain, plug, vacuum) with fault injection (offline / exec timeout / exec failure / state mismatch)
- **MQTT adapter**: sends commands and subscribes to state updates via MQTT topics
- **Home Assistant adapter**: reads state and runs actions via the HA REST API
- **Redis state cache**: fast device-state reads with graceful degradation when Redis is unavailable
- **Manual control**: `POST /api/v1/devices/{id}/control` with capability, parameter, and state-readback checks
- **Preference profile**: temperature preferences, cleaning frequency, etc. stored in the gate for the AI butler to read
- **Risk overrides**: users override the default risk level for a device/type/action
- **AI butler command parsing**: `POST /api/v1/command`, natural language → structured action (OpenAI-compatible model + tool calling)
- **Risk confirmation flow**: `POST /api/v1/actions` + confirm/deny; low-risk runs immediately, high-risk (L2+) awaits user confirmation
- **Action logs**: every action is fully traced (who initiated, who confirmed, outcome)
- **Scene orchestration**: wake up / leave / arrive home / sleep; steps auto-filled from built-in templates on creation, each step runs through the risk confirmation flow
- **Scheduled scenes**: scenes with `trigger=schedule` run automatically at the set time
- **Emergency stop**: home-level "circuit breaker" — freezes AI/scene automation and cancels pending actions (manual control still works)
- **Action rollback**: undo an executed action and restore the previous state (one-way actions are not rollback-able)
- **High-risk push notifications**: active notification (Webhook) when confirmation is needed, with silent degradation on failure
- **Web console**: mobile-first single-page app usable from a phone browser — sign-up/login, device control, AI butler chat, high-risk confirmation, scene runs, emergency stop/rollback, preferences and risk-level settings
- `trace_id` across requests, unified response shape, unified error codes, structured JSON logging
- All tunable parameters centralized in `app/config.py`, zero hard-coding

## 3. Not Yet Implemented

The following capabilities are designed but **not yet implemented** — listed for roadmap reference only:

- Multi-model configuration, routing and failover
- Retry, idempotency, manual takeover (partially reserved in config)
- Offline degradation, unified async adapters, and base-class defaults for timeout / idempotency / concurrency locks
- Native app client (currently a web console, usable from a mobile browser)

---

## 4. Quick Start (Docker Compose)

Prerequisites: Docker + Docker Compose.

```bash
# 1. Clone and enter the project directory
cd smarthome-core

# 2. Prepare environment variables (.env is gitignored, never committed)
cp .env.example .env
#    Edit JWT_SECRET in .env as needed (must be a strong random value in production)

# 3. Start (database migrations run automatically before the app starts)
docker compose up -d --build

# 4. Check service status
docker compose ps

# 5. Verify the health check
curl http://localhost:8000/health
# Expected: {"code":0,"trace_id":"tr_...","data":{"status":"ok"}}

# 6. Open the Swagger docs
#    http://localhost:8000/docs

# 7. Open the web console (mobile or desktop browser)
#    http://localhost:8000/
```

Service topology: `app` (FastAPI, 8000) + `postgres:16` (5432) + `redis:7` (6379) + `eclipse-mosquitto:2` (1883).

## 5. Environment Variables

All settings can be overridden via environment variables; defaults live in `app/config.py`. Common ones:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg2://smarthome:smarthome@localhost:5432/smarthome` | PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection string |
| `JWT_SECRET` | `dev-only-secret-change-me` | JWT signing secret, **must be replaced in production** |
| `JWT_EXPIRE_SECONDS` | `86400` | Token lifetime (seconds) |
| `CONFIRM_TIMEOUT_SECONDS` | `60` | L2 confirmation timeout |
| `DEVICE_EXEC_TIMEOUT_SECONDS` | `5` | Device execution timeout |
| `READBACK_DELAY_MS` | `500` | Readback delay |
| `READBACK_WINDOW_SECONDS` | `10` | Readback window |
| `MAX_RETRY` | `3` | Max retry count |
| `RETRY_BACKOFF_SECONDS` | `1,2,4` | Retry backoff |
| `DEVICE_QUEUE_TIMEOUT_SECONDS` | `30` | Per-device queue limit |
| `MODEL_TIMEOUT_SECONDS` | `10` | Model timeout |
| `MODEL_FAILOVER_THRESHOLD` | `3` | Model failover threshold (consecutive failures) |
| `IDEMPOTENCY_WINDOW_SECONDS` | `30` | Idempotency window |
| `MODEL_BASE_URL` | empty | AI model API base URL (OpenAI-compatible; leave empty to disable the model) |
| `MODEL_API_KEY` | empty | AI model API key |
| `MODEL_NAME` | `deepseek-chat` | Model name |
| `SCENE_SCHEDULER_ENABLED` | `true` | Enable the scheduled-scene background scheduler |
| `SCENE_SCHEDULER_INTERVAL_SECONDS` | `60` | Scheduler tick interval (seconds) |
| `CONFIRMATION_WEBHOOK_URL` | empty | Webhook URL notified when a high-risk action awaits confirmation (empty = log only) |

> Of the above, `REDIS_URL`, `MQTT_HOST`, `MQTT_PORT`, `HA_BASE_URL`, `HA_TOKEN`, `MODEL_BASE_URL`, `MODEL_API_KEY`, `MODEL_NAME`, `SCENE_SCHEDULER_ENABLED`, `SCENE_SCHEDULER_INTERVAL_SECONDS`, and `CONFIRMATION_WEBHOOK_URL` are active in the current version; the rest are reserved for later modules (retry, idempotency, manual takeover, etc.).

## 6. Database Migrations (Alembic)

Migration files live in `alembic/versions/`, supporting both `upgrade` and `downgrade`.

```bash
# Run inside the container
docker compose exec app alembic upgrade head      # upgrade to latest
docker compose exec app alembic downgrade base    # roll back to empty database
docker compose exec app alembic current           # show current version
```

Currently 10 tables: `users`, `homes`, `home_members`, `devices`, `device_capabilities`, `home_preferences`, `risk_overrides`, `action_logs`, `scenes`, `scene_steps`.

## 7. Testing

Tests use an isolated in-memory SQLite database, rebuilt per test case, so real data is never touched.

```bash
python3 -m pytest tests/ -v
```

> If pytest in your environment fails due to third-party plugin conflicts, run `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest tests/` to disable plugin auto-loading (this project does not depend on any pytest plugin).

## 8. Demo Script

`scripts/demo.sh` demonstrates the full loop with curl (requires a running service and an empty database):

```bash
bash scripts/demo.sh
# Override demo accounts via environment variables:
#   DEMO_USER / DEMO_PASSWORD / DEMO_USER2 / BASE_URL
```

Covers: health check → register → login → bind 5 device types → list → capabilities → live/cached state → manual control (including invalid-param E1005) → offline device (E1006) → unauthorized access (E1002) → unsupported protocol (E1005).

## 9. API Documentation

After startup, visit `http://localhost:8000/docs` (Swagger UI) or `http://localhost:8000/openapi.json`.

Endpoint overview:

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/api/v1/auth/register` | Register user (auto-creates home, owner) |
| POST | `/api/v1/auth/login` | Login |
| GET | `/api/v1/users/me` | Get current user and home role |
| POST | `/api/v1/devices` | Bind device (device_id generated server-side) |
| GET | `/api/v1/devices` | List devices (filter by type/online) |
| GET | `/api/v1/devices/{device_id}` | Device detail |
| GET | `/api/v1/devices/{device_id}/state` | State query (live by default; `?cached=true` returns cache and marks stale) |
| GET | `/api/v1/devices/{device_id}/capabilities` | Capability declaration |
| POST | `/api/v1/devices/{device_id}/control` | Manual control (owner/member, bypasses AI) |
| PUT | `/api/v1/settings/preferences` | Upsert a preference item |
| GET | `/api/v1/settings/preferences` | List preferences |
| DELETE | `/api/v1/settings/preferences/{key}` | Delete a preference item |
| PUT | `/api/v1/settings/risk-overrides` | Upsert a risk-override rule |
| GET | `/api/v1/settings/risk-overrides` | List risk-override rules |
| DELETE | `/api/v1/settings/risk-overrides/{id}` | Delete a risk-override rule |
| POST | `/api/v1/command` | Natural-language command parsing (AI butler) |
| POST | `/api/v1/actions` | Create action (low-risk runs immediately, high-risk awaits confirmation) |
| GET | `/api/v1/actions` | Action logs / action request list |
| POST | `/api/v1/actions/{id}/confirm` | Confirm and execute |
| POST | `/api/v1/actions/{id}/deny` | Deny |
| POST | `/api/v1/actions/{id}/rollback` | Roll back an executed action |
| POST | `/api/v1/scenes` | Create scene (built-in type auto-fills steps) |
| GET | `/api/v1/scenes` | List scenes |
| GET | `/api/v1/scenes/templates` | Built-in scene templates |
| GET | `/api/v1/scenes/{id}` | Scene detail |
| PUT | `/api/v1/scenes/{id}` | Update scene |
| DELETE | `/api/v1/scenes/{id}` | Delete scene |
| POST | `/api/v1/scenes/{id}/run` | Run scene |
| GET | `/api/v1/emergency/status` | Emergency-stop status |
| POST | `/api/v1/emergency/stop` | Emergency stop (circuit breaker, owner) |
| POST | `/api/v1/emergency/resume` | Resume (clear emergency stop, owner) |

Unified response shape: success `{"code":0,"trace_id":"tr_xxx","data":{...}}`; failure `{"code":"E1xxx","trace_id":"tr_xxx","message":"...","detail":{...}}`. Every response carries an `X-Trace-Id` header.

## 10. Writing a Device Adapter

Adding a new device protocol requires **no changes to core code** — just two steps:

**Step 1: implement an adapter** inheriting `DeviceAdapter` from `app/adapters/base.py`:

```python
from app.adapters.base import DeviceAdapter, ExecResult

class MyAdapter(DeviceAdapter):
    protocol = "my_protocol"   # matches the protocol field used when binding a device

    def get_state(self, device) -> dict:
        ...                     # live query; raise DeviceOfflineError when offline

    def execute(self, device, action: str, params: dict) -> ExecResult:
        ...                     # run the action, return ExecResult(success, reason)

    def capabilities(self, device_type: str) -> list[dict]:
        ...                     # return [{action, params_schema, risk_level}, ...]
```

**Step 2: register it** in `app/services/adapter_registry.py`:

```python
registry.register(MyAdapter())
```

Key points:

- The core control layer only talks to the `DeviceAdapter` abstraction and is unaware of any specific protocol;
- `risk_level` is a **server-side safety attribute** that no adapter or client may bypass; capability declarations for the 5 built-in device types live in `app/services/capability_defaults.py`;
- Adapters must handle timeout, idempotency, and concurrency locks themselves (`mqtt` / `ha` are currently synchronous; unified async adapters and base-class defaults are planned for a later version).

## 11. Known Limitations

- Mock device state lives in process memory and resets on service restart;
- MQTT / HA adapters are **synchronous**; real end-to-end devices are not yet tested, and connecting real gateways requires switching to async;
- MQTT state reporting relies on the convention that the last segment of `topic_prefix` matches `device_id`; re-verify when connecting real gateways;
- Scheduled scenes trigger at minute-level `HH:MM` in the server's local time; complex rules like timezone/weekday are not supported;
- High-risk push notifications are currently Webhook + structured logs; APNs / FCM and other mobile push channels are not built in;
- No multi-model routing / failover, no automatic retry / idempotency (all planned for later versions);
- Tests rely on an in-memory SQLite database, which differs slightly from production PostgreSQL (e.g. constraint timing).

## 12. Roadmap

| Stage | Content |
|---|---|
| v0.1.0-alpha | Project skeleton + auth/homes/permissions + device model and Mock adapter (done) |
| v0.2.0-alpha | MQTT / Home Assistant adapters + Redis state cache + manual control endpoint (done) |
| v0.3.0-alpha | Preference profile + risk overrides + AI command parsing + risk confirmation flow + action logs (done) |
| v0.4.0-alpha | Scene orchestration + scheduled scenes (done) |
| v0.5.0-alpha | Emergency stop + action rollback + high-risk push notifications (done) |
| v0.6.0-alpha | Web console (full loop operable from a mobile browser) (current) |
| Later | Native app / multi-model routing / retry & idempotency / offline degradation / plugin system / commercial licensing |

## 13. Open Source Scope

The current version open-sources the base framework, auth, permissions, device model, Mock / MQTT / Home Assistant adapters, preference profile, risk overrides, AI command parsing, risk confirmation flow, scene orchestration, emergency stop, action rollback, web console, tests, and docs. Real vendor protocols, commercial modules, customer data, keys, and deployment details are not in this repository.

## 14. License

This project is licensed under the [Apache License 2.0](LICENSE). Third-party component licenses are listed in [docs/third-party-notices.md](docs/third-party-notices.md).
