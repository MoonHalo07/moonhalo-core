/* ===== 智能家居控制台 前端逻辑 ===== */
'use strict';

const API = '/api/v1';
const TOKEN_KEY = 'smarthome_token';

// 设备类型元信息
const DEVICE_META = {
  ac: { label: '空调', icon: '❄️' },
  light: { label: '灯', icon: '💡' },
  curtain: { label: '窗帘', icon: '🪟' },
  plug: { label: '插座', icon: '🔌' },
  vacuum: { label: '扫地机', icon: '🤖' },
};

const ACTION_LABEL = {
  turn_on: '打开', turn_off: '关闭', set_temperature: '调温度', set_mode: '切换模式',
  set_brightness: '调亮度', open: '打开', close: '关闭', stop: '停止',
  set_position: '调位置', start_clean: '开始清扫', return_to_dock: '回充',
};

const RISK_LABEL = { L0: 'L0·低', L1: 'L1·低', L2: 'L2·高', L3: 'L3·极高' };
const SCENE_LABEL = { morning: '🌅 起床', away: '🚪 离家', home: '🏠 回家', sleep: '🌙 睡眠', custom: '✨ 自定义' };

// 全局状态
let currentRole = 'owner';
let devicesCache = [];

/* ===== 基础工具 ===== */
function $(id) { return document.getElementById(id); }

function toast(msg, type) {
  const el = $('toast');
  el.textContent = msg;
  el.className = 'toast' + (type ? ' ' + type : '');
  el.hidden = false;
  clearTimeout(el._t);
  el._t = setTimeout(() => { el.hidden = true; }, 2600);
}

async function api(path, method, body) {
  const headers = { 'Content-Type': 'application/json' };
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) headers['Authorization'] = 'Bearer ' + token;
  const opts = { method: method || 'GET', headers };
  if (body !== undefined) opts.body = JSON.stringify(body);
  let res;
  try {
    res = await fetch(API + path, opts);
  } catch (e) {
    throw new Error('网络请求失败，请检查服务是否在运行');
  }
  const data = await res.json().catch(() => ({ code: 'E5000', message: '响应解析失败' }));
  if (data.code !== 0) {
    const err = new Error(data.message || '请求失败');
    err.code = data.code;
    err.detail = data.detail;
    throw err;
  }
  return data.data;
}

function reasonToText(reason) {
  const map = {
    no_devices: '家里还没有设备，先点「+ 绑定设备」添加一台',
    model_not_configured_or_no_call: 'AI 模型未配置，需要设置 MODEL_BASE_URL 与 MODEL_API_KEY 环境变量',
    emergency_stop: '当前已紧急停止，AI 管家暂停服务',
    invalid_device: '没听懂要操作哪台设备',
  };
  if (map[reason]) return map[reason];
  if (reason && reason.startsWith('unsupported_action:')) return '该设备不支持这个操作';
  if (reason && reason.startsWith('invalid_params:')) return '指令里的参数不对';
  if (reason && reason.startsWith('unexpected_tool:')) return 'AI 返回了无法识别的指令';
  return '没听懂，换个说法试试';
}

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function fmtTime(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  const p = n => String(n).padStart(2, '0');
  return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

/* ===== 登录 / 注册 ===== */
function showAuth() {
  $('app').hidden = true;
  $('auth-page').hidden = false;
}
function showApp() {
  $('auth-page').hidden = true;
  $('app').hidden = false;
}

function authError(msg) {
  const el = $('auth-error');
  el.textContent = msg;
  el.hidden = !msg;
}

async function doAuth(isRegister) {
  const username = $('auth-username').value.trim();
  const password = $('auth-password').value;
  authError('');
  if (username.length < 3) return authError('用户名至少 3 个字符');
  if (password.length < 6) return authError('密码至少 6 位');
  try {
    const data = await api(isRegister ? '/auth/register' : '/auth/login', 'POST', { username, password });
    localStorage.setItem(TOKEN_KEY, data.access_token);
    showApp();
    await loadAll();
  } catch (e) {
    authError(e.message);
  }
}

function logout() {
  localStorage.removeItem(TOKEN_KEY);
  showAuth();
}

/* ===== Tab 切换 ===== */
function switchTab(tab) {
  document.querySelectorAll('.tab-panel').forEach(p => { p.hidden = p.id !== 'tab-' + tab; });
  document.querySelectorAll('.tab-item').forEach(b => { b.classList.toggle('active', b.dataset.tab === tab); });
  if (tab === 'logs') loadLogs();
  if (tab === 'settings') { loadPrefs(); loadRisks(); }
  if (tab === 'scenes') loadScenes();
}

/* ===== 全局加载 ===== */
async function loadAll() {
  try {
    const me = await api('/users/me');
    currentRole = me.role;
    $('topbar-role').textContent = me.role === 'owner' ? '管理员 · owner' : (me.role === 'member' ? '成员 · member' : '访客 · guest');
    await refreshEmergency();
    await loadDevices();
    await loadPending();
    await loadScenes();
  } catch (e) {
    if (e.code === 'E1001') { localStorage.removeItem(TOKEN_KEY); showAuth(); return; }
    toast(e.message, 'err');
  }
}

/* ===== 急停 ===== */
async function refreshEmergency() {
  try {
    const s = await api('/emergency/status');
    $('emergency-banner').hidden = !s.emergency_stop;
    $('btn-emergency').textContent = s.emergency_stop ? '已急停' : '急停';
    $('btn-emergency').disabled = s.emergency_stop;
  } catch (e) { /* 忽略 */ }
}

async function emergencyStop() {
  if (!confirm('确定要紧急停止吗？\n将冻结 AI 与场景自动操作，并取消所有待确认动作。')) return;
  try {
    await api('/emergency/stop', 'POST');
    toast('已紧急停止，AI 与场景断流', 'ok');
    await loadAll();
  } catch (e) { toast(e.message, 'err'); }
}

async function emergencyResume() {
  try {
    await api('/emergency/resume', 'POST');
    toast('已恢复正常运行', 'ok');
    await loadAll();
  } catch (e) { toast(e.message, 'err'); }
}

/* ===== 设备 ===== */
async function loadDevices() {
  try {
    const list = await api('/devices');
    devicesCache = list;
    // 并发拉取每台设备状态（缓存优先）
    const states = await Promise.all(list.map(d => api('/devices/' + d.device_id + '/state?cached=true').catch(() => null)));
    $('device-empty').hidden = list.length > 0;
    $('device-list').innerHTML = list.map((d, i) => renderDeviceCard(d, states[i])).join('');
  } catch (e) { toast(e.message, 'err'); }
}

function stateSummary(type, state) {
  if (!state) return '未知';
  switch (type) {
    case 'ac': return state.power === 'on' ? `开 · ${state.temperature}°C` : '关';
    case 'light': return state.power === 'on' ? `开 · 亮度${state.brightness}%` : '关';
    case 'curtain': return state.position === 100 ? '全开' : state.position === 0 ? '全关' : `开 ${state.position}%`;
    case 'plug': return state.power === 'on' ? '通电' : '断电';
    case 'vacuum': return ({ docked: '待机', cleaning: '清扫中', returning: '回充中' })[state.status] || state.status;
    default: return JSON.stringify(state);
  }
}

function renderDeviceCard(d, stateData) {
  const meta = DEVICE_META[d.device_type] || { label: d.device_type, icon: '📦' };
  const state = stateData ? stateData.state : null;
  const on = state && (state.power === 'on' || state.status === 'cleaning' || state.position > 0);
  const badge = d.online === false
    ? '<span class="device-state-badge badge-unknown">离线</span>'
    : (on ? '<span class="device-state-badge badge-on">运行中</span>' : '<span class="device-state-badge badge-off">待机</span>');
  const staleMark = stateData && stateData.stale ? '<span class="log-sub">（缓存）</span>' : '';
  return `
    <div class="device-card ${d.online === false ? 'offline' : ''}">
      <div class="device-head">
        <div class="device-name"><span class="device-ico">${meta.icon}</span>${esc(d.name)}</div>
        ${badge}
      </div>
      <div class="device-controls">${buildControls(d, state)}</div>
      <div class="device-extra">状态：${esc(stateSummary(d.device_type, state))} ${staleMark} · ${meta.label}</div>
    </div>`;
}

function buildControls(d, state) {
  const id = d.device_id;
  const t = d.device_type;
  const on = state && state.power === 'on';
  let html = '';
  if (t === 'ac') {
    html += `<button class="ctrl-btn ${on ? 'active' : ''}" onclick="controlDevice('${id}','${on ? 'turn_off' : 'turn_on'}')">${on ? '关闭' : '开启'}</button>`;
    html += `<div class="stepper">
      <button onclick="stepTemp('${id}',-1)">−</button>
      <span class="stepper-val">${state ? state.temperature : '--'}°C</span>
      <button onclick="stepTemp('${id}',1)">＋</button>
    </div>`;
    html += `<select class="ctrl-btn" onchange="setMode('${id}',this.value)" style="padding:7px 10px;font-size:13px;">
      ${['cool', 'heat', 'fan', 'dry', 'auto'].map(m => `<option value="${m}" ${state && state.mode === m ? 'selected' : ''}>${{ cool: '制冷', heat: '制热', fan: '送风', dry: '除湿', auto: '自动' }[m]}</option>`).join('')}
    </select>`;
  } else if (t === 'light') {
    html += `<button class="ctrl-btn ${on ? 'active' : ''}" onclick="controlDevice('${id}','${on ? 'turn_off' : 'turn_on'}')">${on ? '关闭' : '开启'}</button>`;
    html += `<div class="device-extra"><input type="range" min="1" max="100" value="${state ? state.brightness : 50}" onchange="controlDevice('${id}','set_brightness',{brightness:parseInt(this.value)})"></div>`;
  } else if (t === 'curtain') {
    const pos = state ? state.position : 0;
    html += `<button class="ctrl-btn ${pos > 0 ? 'active' : ''}" onclick="controlDevice('${id}','open')">打开</button>`;
    html += `<button class="ctrl-btn ${pos === 0 ? 'active' : ''}" onclick="controlDevice('${id}','close')">关闭</button>`;
    html += `<button class="ctrl-btn" onclick="controlDevice('${id}','stop')">停止</button>`;
    html += `<div class="device-extra"><input type="range" min="0" max="100" value="${pos}" onchange="controlDevice('${id}','set_position',{position:parseInt(this.value)})"></div>`;
  } else if (t === 'plug') {
    html += `<button class="ctrl-btn ${on ? 'active' : ''}" onclick="controlDevice('${id}','${on ? 'turn_off' : 'turn_on'}')">${on ? '断电' : '通电'}</button>`;
  } else if (t === 'vacuum') {
    const cleaning = state && state.status === 'cleaning';
    html += `<button class="ctrl-btn ${cleaning ? 'active' : ''}" onclick="controlDevice('${id}','start_clean')">开始清扫</button>`;
    html += `<button class="ctrl-btn" onclick="controlDevice('${id}','return_to_dock')">回充</button>`;
  }
  return html;
}

async function controlDevice(deviceId, action, params) {
  try {
    await api('/devices/' + deviceId + '/control', 'POST', { action, params: params || {} });
    toast('已执行', 'ok');
    await loadDevices();
  } catch (e) { toast(e.message, 'err'); }
}

async function stepTemp(deviceId, delta) {
  const d = devicesCache.find(x => x.device_id === deviceId);
  if (!d) return;
  const s = await api('/devices/' + deviceId + '/state?cached=true').catch(() => null);
  const cur = (s && s.state && s.state.temperature) || 26;
  const next = Math.max(16, Math.min(30, cur + delta));
  controlDevice(deviceId, 'set_temperature', { temperature: next });
}

async function setMode(deviceId, mode) {
  controlDevice(deviceId, 'set_mode', { mode });
}

/* ===== 绑定设备 ===== */
function showBindDevice() {
  $('modal-title').textContent = '绑定设备';
  $('modal-body').innerHTML = `
    <div class="form-group"><label>设备名称</label><input id="bind-name" type="text" placeholder="如：客厅空调"></div>
    <div class="form-group"><label>设备类型</label>
      <select id="bind-type">
        <option value="ac">❄️ 空调</option><option value="light">💡 灯</option>
        <option value="curtain">🪟 窗帘</option><option value="plug">🔌 插座</option><option value="vacuum">🤖 扫地机</option>
      </select>
    </div>
    <div class="form-group"><label>接入协议</label>
      <select id="bind-protocol">
        <option value="mock">虚拟设备（演示用）</option>
        <option value="mqtt">MQTT</option><option value="ha">Home Assistant</option>
      </select>
    </div>
    <button class="btn btn-primary btn-block" onclick="submitBind()">绑定</button>`;
  showModal();
}

async function submitBind() {
  const name = $('bind-name').value.trim();
  const device_type = $('bind-type').value;
  const protocol = $('bind-protocol').value;
  if (!name) return toast('请输入设备名称', 'err');
  try {
    await api('/devices', 'POST', { name, device_type, protocol, adapter_config: {} });
    hideModal();
    toast('设备已绑定', 'ok');
    await loadDevices();
  } catch (e) { toast(e.message, 'err'); }
}

/* ===== AI 管家 ===== */
async function sendCommand(text) {
  const reply = $('ai-reply');
  const input = $('ai-input');
  const txt = (text || input.value).trim();
  if (!txt) return;
  $('btn-ai-send').disabled = true;
  reply.hidden = false;
  reply.className = 'ai-reply';
  reply.textContent = '🤖 正在理解…';
  try {
    const r = await api('/command', 'POST', { text: txt });
    if (!r.parsed) {
      reply.className = 'ai-reply warn';
      reply.textContent = '⚠️ ' + reasonToText(r.reason);
      return;
    }
    const it = r.intent;
    reply.className = 'ai-reply ok';
    reply.textContent = `✅ 已理解：对「${it.device_name}」执行「${ACTION_LABEL[it.action] || it.action}」，风险 ${RISK_LABEL[it.risk_level] || it.risk_level}`;
    // 发起动作（走风险确认流）
    const act = await api('/actions', 'POST', { device_id: it.device_id, action: it.action, params: it.params || {}, source: 'ai' });
    if (act.status === 'executed') {
      reply.textContent += '\n✅ 已执行完成';
    } else if (act.status === 'requested') {
      reply.textContent += '\n⚠️ 这是高危动作，已提交待你确认';
    }
    await loadDevices();
    await loadPending();
  } catch (e) {
    reply.className = 'ai-reply err';
    reply.textContent = '❌ ' + e.message;
  } finally {
    $('btn-ai-send').disabled = false;
    input.value = '';
  }
}

/* ===== 待确认 ===== */
async function loadPending() {
  try {
    const list = await api('/actions?status=requested');
    $('pending-box').hidden = list.length === 0;
    $('pending-list').innerHTML = list.map(a => `
      <div class="pending-item">
        <div class="p-title">${ACTION_LABEL[a.action] || a.action} · ${RISK_LABEL[a.risk_level] || a.risk_level}</div>
        <div class="p-desc">设备 ${esc(a.device_id)} · 来源 ${esc(a.source)} · ${fmtTime(a.created_at)}</div>
        <div class="p-actions">
          <button class="btn btn-success btn-sm" onclick="confirmAction(${a.id})">同意执行</button>
          <button class="btn btn-ghost btn-sm" onclick="denyAction(${a.id})">拒绝</button>
        </div>
      </div>`).join('');
  } catch (e) { /* 忽略 */ }
}

async function confirmAction(id) {
  try {
    await api('/actions/' + id + '/confirm', 'POST');
    toast('已确认执行', 'ok');
    await loadPending();
    await loadDevices();
  } catch (e) { toast(e.message, 'err'); }
}
async function denyAction(id) {
  try {
    await api('/actions/' + id + '/deny', 'POST');
    toast('已拒绝', 'ok');
    await loadPending();
  } catch (e) { toast(e.message, 'err'); }
}

/* ===== 场景 ===== */
async function loadScenes() {
  try {
    const list = await api('/scenes');
    $('scene-empty').hidden = list.length > 0;
    $('scene-list').innerHTML = list.map(s => `
      <div class="scene-card">
        <span class="scene-ico">${(SCENE_LABEL[s.scene_type] || '✨').split(' ')[0]}</span>
        <div class="scene-info">
          <div class="scene-name">${esc(s.name)}</div>
          <div class="scene-desc">${SCENE_LABEL[s.scene_type] || s.scene_type} · ${s.steps.length} 步${s.trigger === 'schedule' ? ' · 定时 ' + s.schedule_time : ''}</div>
        </div>
        <button class="btn btn-primary btn-sm scene-run" onclick="runScene(${s.id})">运行</button>
      </div>`).join('');
  } catch (e) { /* 忽略 */ }
}

async function runScene(id) {
  try {
    const r = await api('/scenes/' + id + '/run', 'POST');
    let msg = `场景运行完成：执行 ${r.executed.length} 项`;
    if (r.pending_confirmation.length) msg += `，待确认 ${r.pending_confirmation.length} 项`;
    if (r.failed.length) msg += `，失败 ${r.failed.length} 项`;
    toast(msg, r.failed.length ? 'err' : 'ok');
    await loadPending();
    await loadDevices();
  } catch (e) { toast(e.message, 'err'); }
}

function showNewScene() {
  $('modal-title').textContent = '新建场景';
  $('modal-body').innerHTML = `
    <div class="form-group"><label>场景类型</label>
      <select id="scene-type" onchange="onSceneType(this.value)">
        <option value="morning">🌅 起床</option><option value="away">🚪 离家</option>
        <option value="home">🏠 回家</option><option value="sleep">🌙 睡眠</option>
      </select>
    </div>
    <div class="form-group"><label>场景名称</label><input id="scene-name" type="text" placeholder="如：回家"></div>
    <div class="form-group"><label>触发方式</label>
      <select id="scene-trigger" onchange="onSceneTrigger(this.value)">
        <option value="manual">手动触发</option><option value="schedule">定时触发</option>
      </select>
    </div>
    <div class="form-group" id="scene-time-group" hidden><label>定时时间（HH:MM）</label><input id="scene-time" type="time"></div>
    <button class="btn btn-primary btn-block" onclick="submitScene()">创建</button>`;
  onSceneType('morning');
  showModal();
}

function onSceneType(v) {
  const name = { morning: '起床', away: '离家', home: '回家', sleep: '睡眠' }[v];
  $('scene-name').value = name;
}
function onSceneTrigger(v) {
  $('scene-time-group').hidden = v !== 'schedule';
}

async function submitScene() {
  const scene_type = $('scene-type').value;
  const name = $('scene-name').value.trim();
  const trigger = $('scene-trigger').value;
  const schedule_time = trigger === 'schedule' ? $('scene-time').value : null;
  if (!name) return toast('请输入场景名称', 'err');
  if (trigger === 'schedule' && !schedule_time) return toast('请选择定时时间', 'err');
  try {
    await api('/scenes', 'POST', { name, scene_type, trigger, schedule_time, steps: [] });
    hideModal();
    toast('场景已创建（自动按家庭设备填充步骤）', 'ok');
    await loadScenes();
  } catch (e) { toast(e.message, 'err'); }
}

/* ===== 记录 ===== */
async function loadLogs() {
  try {
    const list = await api('/actions');
    $('log-empty').hidden = list.length > 0;
    const stMeta = { executed: ['st-executed', '已执行'], requested: ['st-requested', '待确认'], denied: ['st-denied', '已拒绝'], failed: ['st-failed', '失败'], cancelled: ['st-cancelled', '已取消'] };
    $('log-list').innerHTML = list.map(a => {
      const m = stMeta[a.status] || ['st-requested', a.status];
      const canRollback = a.status === 'executed' && !a.rolled_back && a.rollback_action;
      return `
      <div class="log-item">
        <span class="log-status ${m[0]}"></span>
        <div class="log-main">
          <div class="log-title">${ACTION_LABEL[a.action] || a.action} · ${esc(a.device_id)}</div>
          <div class="log-sub">${m[1]} · ${RISK_LABEL[a.risk_level] || ''} · ${esc(a.source)} · ${fmtTime(a.created_at)}${a.rolled_back ? ' · 已回滚' : ''}</div>
        </div>
        ${canRollback ? `<button class="btn btn-ghost btn-sm log-rollback" onclick="rollbackAction(${a.id})">撤销</button>` : ''}
      </div>`;
    }).join('');
  } catch (e) { toast(e.message, 'err'); }
}

async function rollbackAction(id) {
  try {
    await api('/actions/' + id + '/rollback', 'POST');
    toast('已撤销', 'ok');
    await loadLogs();
    await loadDevices();
  } catch (e) { toast(e.message, 'err'); }
}

/* ===== 设置 ===== */
async function loadPrefs() {
  try {
    const list = await api('/settings/preferences');
    $('pref-list').innerHTML = list.map(p => `
      <div class="pref-item"><div><span class="k">${esc(p.key)}</span> <span class="v">${esc(JSON.stringify(p.value))}</span></div>
      <button class="del-btn" onclick="delPref('${esc(p.key)}')">删除</button></div>`).join('') || '<div class="empty"><p>暂无喜好档案</p></div>';
  } catch (e) { /* 忽略 */ }
}

async function delPref(key) {
  try { await api('/settings/preferences/' + encodeURIComponent(key), 'DELETE'); loadPrefs(); } catch (e) { toast(e.message, 'err'); }
}

async function addPref() {
  const key = $('pref-key').value.trim();
  const raw = $('pref-value').value.trim();
  if (!key) return toast('请输入键', 'err');
  let value = {};
  if (raw) { try { value = JSON.parse(raw); } catch (e) { return toast('值必须是合法 JSON', 'err'); } }
  try {
    await api('/settings/preferences', 'PUT', { key, value });
    $('pref-key').value = ''; $('pref-value').value = '';
    toast('已保存', 'ok');
    loadPrefs();
  } catch (e) { toast(e.message, 'err'); }
}

async function loadRisks() {
  try {
    const list = await api('/settings/risk-overrides');
    $('risk-list').innerHTML = list.map(r => `
      <div class="risk-item"><div><span class="k">${esc(r.device_type)} · ${esc(r.action)}</span> <span class="v">→ ${RISK_LABEL[r.risk_level] || r.risk_level}${r.device_id ? '（单设备）' : '（整类）'}</span></div>
      <button class="del-btn" onclick="delRisk(${r.id})">删除</button></div>`).join('') || '<div class="empty"><p>暂无危险等级覆盖，使用服务端默认</p></div>';
  } catch (e) { /* 忽略 */ }
}

async function delRisk(id) {
  try { await api('/settings/risk-overrides/' + id, 'DELETE'); loadRisks(); } catch (e) { toast(e.message, 'err'); }
}

async function addRisk() {
  const device_type = $('risk-type').value;
  const action = $('risk-action').value.trim();
  const risk_level = $('risk-level').value;
  if (!action) return toast('请输入动作名', 'err');
  try {
    await api('/settings/risk-overrides', 'PUT', { device_type, action, risk_level, device_id: '' });
    $('risk-action').value = '';
    toast('已保存', 'ok');
    loadRisks();
  } catch (e) { toast(e.message, 'err'); }
}

/* ===== 弹窗 ===== */
function showModal() { $('modal-mask').hidden = false; }
function hideModal() { $('modal-mask').hidden = true; }

/* ===== 初始化 ===== */
function init() {
  $('btn-login').onclick = () => doAuth(false);
  $('btn-register').onclick = () => doAuth(true);
  $('btn-logout').onclick = logout;
  $('btn-emergency').onclick = emergencyStop;
  $('btn-resume').onclick = emergencyResume;
  $('btn-bind-device').onclick = showBindDevice;
  $('btn-new-scene').onclick = showNewScene;
  $('btn-ai-send').onclick = () => sendCommand();
  $('btn-pref-add').onclick = addPref;
  $('btn-risk-add').onclick = addRisk;
  $('modal-close').onclick = hideModal;
  $('modal-mask').onclick = e => { if (e.target === $('modal-mask')) hideModal(); };

  // Tab 切换
  document.querySelectorAll('.tab-item').forEach(b => { b.onclick = () => switchTab(b.dataset.tab); });

  // AI 输入回车发送
  $('ai-input').addEventListener('keydown', e => { if (e.key === 'Enter') sendCommand(); });

  // 快捷命令
  document.querySelectorAll('.chip').forEach(c => { c.onclick = () => sendCommand(c.dataset.cmd); });

  // 登录页回车
  $('auth-password').addEventListener('keydown', e => { if (e.key === 'Enter') doAuth(false); });

  if (localStorage.getItem(TOKEN_KEY)) {
    showApp();
    loadAll();
  } else {
    showAuth();
  }
}

document.addEventListener('DOMContentLoaded', init);
