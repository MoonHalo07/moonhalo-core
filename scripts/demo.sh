#!/usr/bin/env bash
# W1 curl 演示脚本：注册 → 登录 → 绑定 5 类设备 → 查列表/能力/状态 → 故障与越权演示
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"

# 演示账号（仅本地虚拟数据，非真实账号；可用环境变量覆盖）
DEMO_USER="${DEMO_USER:-alice}"
DEMO_PASSWORD="${DEMO_PASSWORD:-secret123}"
DEMO_USER2="${DEMO_USER2:-bob}"

json_get() {
  python3 -c "import sys, json; d = json.load(sys.stdin); print(d$1)"
}

step() { echo; echo "===== $1 ====="; }

step "0. 健康检查"
curl -s "$BASE_URL/health"; echo

step "1. 注册 $DEMO_USER（自动创建家庭，角色 owner）"
RESP=$(curl -s -X POST "$BASE_URL/api/v1/auth/register" \
  -H 'Content-Type: application/json' \
  -d "{\"username\": \"$DEMO_USER\", \"password\": \"$DEMO_PASSWORD\"}")
echo "$RESP"
TOKEN=$(echo "$RESP" | json_get "['data']['access_token']")

step "2. 登录"
RESP=$(curl -s -X POST "$BASE_URL/api/v1/auth/login" \
  -H 'Content-Type: application/json' \
  -d "{\"username\": \"$DEMO_USER\", \"password\": \"$DEMO_PASSWORD\"}")
echo "$RESP" | json_get "['code']" | xargs echo "code:"

step "3. 绑定 5 类 Mock 设备（device_id 由服务端生成）"
RESP=$(curl -s -X POST "$BASE_URL/api/v1/devices" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name": "客厅空调", "device_type": "ac", "protocol": "mock"}')
echo "$RESP"
AC_ID=$(echo "$RESP" | json_get "['data']['device_id']")
curl -s -X POST "$BASE_URL/api/v1/devices" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name": "卧室灯", "device_type": "light", "protocol": "mock"}' >/dev/null
curl -s -X POST "$BASE_URL/api/v1/devices" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name": "客厅窗帘", "device_type": "curtain", "protocol": "mock"}' >/dev/null
curl -s -X POST "$BASE_URL/api/v1/devices" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name": "鱼缸插座", "device_type": "plug", "protocol": "mock"}' >/dev/null
curl -s -X POST "$BASE_URL/api/v1/devices" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name": "扫地机", "device_type": "vacuum", "protocol": "mock"}' >/dev/null
echo "已绑定 5 类设备，空调 device_id=$AC_ID"

step "4. 设备列表"
curl -s "$BASE_URL/api/v1/devices" -H "Authorization: Bearer $TOKEN" \
  | json_get "['data']" | python3 -c "import sys, ast; [print(d['device_id'], d['name'], d['device_type'], 'online=' + str(d['online'])) for d in ast.literal_eval(sys.stdin.read())]"

step "5. 空调能力声明（risk_level 由服务端定义）"
curl -s "$BASE_URL/api/v1/devices/$AC_ID/capabilities" -H "Authorization: Bearer $TOKEN"

step "6. 空调实时状态查询（默认实时）"
curl -s "$BASE_URL/api/v1/devices/$AC_ID/state" -H "Authorization: Bearer $TOKEN"

step "7. 空调缓存状态查询（stale=true）"
curl -s "$BASE_URL/api/v1/devices/$AC_ID/state?cached=true" -H "Authorization: Bearer $TOKEN"

step "8. 故障注入：绑定一台离线灯，查状态应返回 E1006"
OFFLINE_LIGHT=$(curl -s -X POST "$BASE_URL/api/v1/devices" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name": "离线灯", "device_type": "light", "protocol": "mock",
       "adapter_config": {"fault_injection": {"offline": true}}}' | json_get "['data']['device_id']")
curl -s -w '\nHTTP %{http_code}\n' "$BASE_URL/api/v1/devices/$OFFLINE_LIGHT/state" \
  -H "Authorization: Bearer $TOKEN"

step "9. 越权演示：注册 $DEMO_USER2，访问 $DEMO_USER 的空调应返回 E1002"
BOB_TOKEN=$(curl -s -X POST "$BASE_URL/api/v1/auth/register" \
  -H 'Content-Type: application/json' \
  -d "{\"username\": \"$DEMO_USER2\", \"password\": \"$DEMO_PASSWORD\"}" | json_get "['data']['access_token']")
curl -s -w '\nHTTP %{http_code}\n' "$BASE_URL/api/v1/devices/$AC_ID/state" \
  -H "Authorization: Bearer $BOB_TOKEN"

step "10. 不支持的协议应返回 E1005"
curl -s -w '\nHTTP %{http_code}\n' -X POST "$BASE_URL/api/v1/devices" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name": "未来设备", "device_type": "ac", "protocol": "zigbee"}'

step "11. 手动控制：开空调（W2）"
curl -s -X POST "$BASE_URL/api/v1/devices/$AC_ID/control" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"action": "turn_on", "params": {}}'

step "12. 手动控制：调温到 26 度（W2，参数过 params_schema 校验）"
curl -s -X POST "$BASE_URL/api/v1/devices/$AC_ID/control" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"action": "set_temperature", "params": {"temperature": 26}}'

step "13. 手动控制：非法参数应返回 E1005（越界温度 99）"
curl -s -w '\nHTTP %{http_code}\n' -X POST "$BASE_URL/api/v1/devices/$AC_ID/control" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"action": "set_temperature", "params": {"temperature": 99}}'

echo
echo "===== 演示完成 ====="
