/* Team 639 智慧物流监测调度系统 · 监控大屏前端（零外部依赖） */
const state = { selectedDevice: null, selectedShipment: null, tab: 'shipment' };
const TOKEN_KEY = 'token639';
const USER_KEY = 'user639';

const $ = (id) => document.getElementById(id);
const currentUser = () => {
  try { return JSON.parse(localStorage.getItem(USER_KEY) || '{}') || {}; } catch { return {}; }
};
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmtTime = (s) => s ? new Date(s).toLocaleString('zh-CN', { hour12: false }) : '--';
const fmtVal = (v, unit = '') => v === null || v === undefined ? '--' : `${Number(v).toFixed(1)}${unit}`;

function goLogin() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  location.replace('/login?next=' + encodeURIComponent(location.pathname + location.search));
}

async function api(path, options = {}) {
  const token = localStorage.getItem(TOKEN_KEY);
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };
  const res = await fetch(path, { ...options, headers });
  if (res.status === 401) { goLogin(); throw new Error('登录已过期，请重新登录'); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}

function renderKpi(data) {
  const s = data.stats;
  const online = s.devices.online || 0, total = Object.values(s.devices).reduce((a, b) => a + b, 0);
  const transit = s.shipments.in_transit || 0, ships = Object.values(s.shipments).reduce((a, b) => a + b, 0);
  const open = s.alerts.filter((a) => a.status === 'open').reduce((a, b) => a + b.count, 0);
  const critical = s.alerts.filter((a) => a.status === 'open' && a.severity === 'critical').reduce((a, b) => a + b.count, 0);
  $('kpi-online').textContent = `${online} / ${total}`;
  $('kpi-devices-sub').textContent = `离线 ${s.devices.offline || 0} 台`;
  $('kpi-transit').textContent = transit;
  $('kpi-shipments-sub').textContent = `总运单 ${ships} · 已签收 ${s.shipments.delivered || 0}`;
  $('kpi-alerts').textContent = open;
  $('kpi-alerts-sub').textContent = `严重 ${critical} · 未关闭`;
  $('kpi-telemetry').textContent = s.telemetry_count;
  $('mqtt-mode').textContent = `接入模式：${data.mqtt_mode === 'external' ? '外部 MQTT Broker' : '内置内存总线'}`;
  $('clock').textContent = fmtTime(data.server_time);
}

function renderDevices(data) {
  const rows = data.devices.map((d) => {
    const t = data.latest_telemetry[d.device_id] || {};
    return `<tr data-device="${esc(d.device_id)}">
      <td><strong>${esc(d.device_id)}</strong></td>
      <td>${esc(d.name)}</td>
      <td><span class="status status-${esc(d.status)}">${d.status === 'online' ? '在线' : '离线'}</span></td>
      <td>${fmtVal(t.temperature, '°C')}</td>
      <td>${fmtVal(t.humidity, '%')}</td>
      <td>${fmtVal(t.battery, '%')}</td>
      <td>${fmtTime(d.last_seen)}</td>
    </tr>`;
  });
  $('device-rows').innerHTML = rows.length ? rows.join('') : '<tr><td colspan="7" class="empty">暂无设备，请运行设备模拟器或新增设备</td></tr>';
  $('device-rows').querySelectorAll('tr[data-device]').forEach((tr) => {
    tr.onclick = () => selectDevice(tr.dataset.device);
  });
  if (!state.selectedDevice && data.devices.length) selectDevice(data.devices[0].device_id);
}

function renderAlerts(alerts) {
  const list = $('alert-list');
  if (!alerts.length) { list.innerHTML = '<div class="empty">当前无异常告警，货物状态良好</div>'; return; }
  list.innerHTML = alerts.map((a) => `<div class="alert-item ${esc(a.severity)} ${esc(a.status)}">
    <div><div class="msg">${esc(a.message)}</div>
      <div class="meta">${fmtTime(a.created_at)} · ${a.rule} · ${a.status === 'open' ? '待处理' : '已处理'}</div></div>
    ${a.status === 'open' ? `<button class="btn btn-sm" data-ack="${a.id}">确认</button>` : ''}
  </div>`).join('');
  list.querySelectorAll('button[data-ack]').forEach((btn) => {
    btn.onclick = async () => {
      await api(`/api/alerts/${btn.dataset.ack}/ack`, { method: 'POST', body: JSON.stringify({ status: 'acknowledged', operator: '监控值班员' }) });
      refresh();
    };
  });
}

function renderShipments(shipments) {
  const list = $('shipment-list');
  if (!shipments.length) { list.innerHTML = '<div class="empty">暂无运单</div>'; return; }
  list.innerHTML = shipments.map((s) => `<div class="ship-item ${state.selectedShipment === s.tracking_no ? 'active' : ''}" data-ship="${esc(s.tracking_no)}">
    <div><span class="no">${esc(s.tracking_no)}</span> <span class="status status-${esc(s.status)}">${statusText(s.status)}</span></div>
    <div class="desc">${esc(s.goods_name)} · ${esc(s.origin)} → ${esc(s.destination)}</div>
    <div class="desc">设备 ${esc(s.device_id || '未绑定')} · ${esc(s.driver || '待调度')}</div>
  </div>`).join('');
  list.querySelectorAll('[data-ship]').forEach((el) => {
    el.onclick = () => selectShipment(el.dataset.ship);
  });
  if (!state.selectedShipment && shipments.length) selectShipment(shipments[0].tracking_no);
}

const statusText = (s) => ({ created: '已创建', in_transit: '运输中', delivered: '已签收', exception: '异常', assigned: '已指派' }[s] || s);

function renderTrace(events) {
  const box = $('trace-box');
  if (!events.length) { box.innerHTML = '<div class="empty">暂无溯源事件</div>'; return; }
  box.innerHTML = [...events].reverse().map((e) => `<div class="trace-item">
    <div><span class="step">${esc(e.step)}</span><span class="time">${fmtTime(e.ts)}</span></div>
    <div class="desc">${esc(e.location)}${e.description ? ' · ' + esc(e.description) : ''}${e.operator ? ' · ' + esc(e.operator) : ''}</div>
  </div>`).join('');
}

function renderDispatch(orders) {
  const isAdmin = currentUser().role === 'admin';
  const rows = orders.map((o) => {
    const delBtn = isAdmin
      ? `<button type="button" class="btn btn-danger btn-xs" data-del-dispatch="${o.id}" data-shipment-id="${esc(o.shipment_id)}" data-driver="${esc(o.driver)}" title="删除该调度单">删除</button>`
      : `<button type="button" class="btn btn-xs" disabled title="仅管理员可删除调度单">删除</button>`;
    return `<tr><td>${esc(o.shipment_id)}</td><td>${esc(o.driver)}</td><td>${esc(o.vehicle_plate)}</td><td>${esc(o.route || '--')}</td><td>${Number(o.estimated_hours).toFixed(1)} h</td><td><span class="status status-${esc(o.status)}">${statusText(o.status)}</span></td><td>${delBtn}</td></tr>`;
  });
  $('dispatch-rows').innerHTML = rows.length ? rows.join('') : '<tr><td colspan="7" class="empty">暂无调度单</td></tr>';
}

function selectDevice(deviceId) {
  state.selectedDevice = deviceId;
  $('chart-device').textContent = deviceId;
  loadChart(deviceId);
}

async function loadChart(deviceId) {
  try {
    const rows = await api(`/api/telemetry?device_id=${encodeURIComponent(deviceId)}&limit=60`);
    drawChart(rows.reverse());
    const last = rows[rows.length - 1];
    $('chart-meta').textContent = last ? `最新帧 ${fmtTime(last.ts)} · 温度 ${fmtVal(last.temperature, '°C')} · 湿度 ${fmtVal(last.humidity, '%')} · 电量 ${fmtVal(last.battery, '%')} · 震动 ${fmtVal(last.vibration, 'g')} · RSSI ${last.rssi ?? '--'} dBm` : '该设备暂无遥测数据';
  } catch (e) { $('chart-meta').textContent = `加载失败：${e.message}`; }
}

function drawChart(rows) {
  const canvas = $('trend-chart');
  const rect = canvas.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.max(300, rect.width) * dpr;
  canvas.height = 210 * dpr;
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);
  const W = Math.max(300, rect.width), H = 210;
  ctx.clearRect(0, 0, W, H);
  const pad = { l: 38, r: 38, t: 12, b: 26 };
  const plotW = W - pad.l - pad.r, plotH = H - pad.t - pad.b;
  // 网格
  ctx.strokeStyle = '#243650'; ctx.lineWidth = 1;
  ctx.fillStyle = '#8fa6c4'; ctx.font = '10px sans-serif';
  for (let i = 0; i <= 4; i++) {
    const y = pad.t + plotH * i / 4;
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
    ctx.fillText(String(100 - i * 25), 6, y + 3);
    ctx.fillText(String(50 - i * 12.5), W - pad.r + 6, y + 3);
  }
  if (rows.length < 2) { ctx.fillStyle = '#8fa6c4'; ctx.fillText('数据不足，等待设备上报...', W / 2 - 60, H / 2); return; }
  const series = [
    { key: 'temperature', color: '#ff6b6b', scale: (v) => (v + 20) / 100 * 100 },
    { key: 'humidity', color: '#39d3ff', scale: (v) => v },
    { key: 'battery', color: '#36d399', scale: (v) => v },
  ];
  series.forEach((s) => {
    ctx.strokeStyle = s.color; ctx.lineWidth = 2; ctx.beginPath();
    rows.forEach((r, i) => {
      const v = r[s.key];
      if (v === null || v === undefined) return;
      const x = pad.l + plotW * i / (rows.length - 1);
      const y = pad.t + plotH - Math.max(0, Math.min(100, s.scale(v))) / 100 * plotH;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();
  });
  ctx.fillStyle = '#8fa6c4';
  ctx.fillText(fmtTime(rows[0].ts).slice(5, 16), pad.l, H - 6);
  ctx.fillText(fmtTime(rows[rows.length - 1].ts).slice(5, 16), W - pad.r - 90, H - 6);
}

async function selectShipment(trackingNo) {
  state.selectedShipment = trackingNo;
  try {
    const data = await api(`/api/shipments/${encodeURIComponent(trackingNo)}/trace`);
    renderTrace(data.events);
    document.querySelectorAll('.ship-item').forEach((el) => el.classList.toggle('active', el.dataset.ship === trackingNo));
  } catch (e) { $('trace-box').innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
}

async function refresh() {
  try {
    const [dash, alerts, ships, dispatch] = await Promise.all([
      api('/api/dashboard'), api('/api/alerts?limit=20'), api('/api/shipments'), api('/api/dispatch'),
    ]);
    renderKpi(dash);
    renderDevices(dash);
    renderAlerts(alerts);
    renderShipments(ships);
    renderDispatch(dispatch);
    if (state.selectedDevice) loadChart(state.selectedDevice);
    if (state.selectedShipment) selectShipment(state.selectedShipment);
    const msg = $('form-msg');
    if (msg && msg.textContent.startsWith('数据刷新失败')) msg.textContent = '';
  } catch (e) {
    $('form-msg').textContent = `数据刷新失败：${e.message}`;
  }
}

async function refreshNow() {
  const btn = $('btn-refresh');
  const label = '立即刷新';
  btn.disabled = true;
  btn.textContent = '刷新中…';
  try {
    await refresh();
    btn.textContent = '已刷新 ' + new Date().toLocaleTimeString('zh-CN', { hour12: false });
  } finally {
    btn.disabled = false;
    setTimeout(() => { btn.textContent = label; }, 1500);
  }
}

// 三个表单共用同一个 <form>：必须禁用非当前标签页的控件，
// 否则隐藏表单里的 required 字段仍会参与浏览器原生校验，导致提交被静默拦截。
function syncFormFields() {
  ['shipment', 'dispatch', 'event'].forEach((k) => {
    const box = $(`form-${k}`);
    box.classList.toggle('hidden', k !== state.tab);
    box.querySelectorAll('input, select, textarea').forEach((el) => {
      el.disabled = k !== state.tab;
    });
  });
}

document.querySelectorAll('.tab').forEach((tab) => {
  tab.onclick = () => {
    state.tab = tab.dataset.tab;
    document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('active', t === tab));
    syncFormFields();
    const msg = $('form-msg');
    if (msg) { msg.className = 'form-msg'; msg.textContent = ''; }
  };
});

$('op-form').querySelector('button[type="submit"]').addEventListener('click', () => {
  const form = $('op-form');
  const msg = $('form-msg');
  if (!form.checkValidity()) {
    msg.className = 'form-msg error';
    msg.textContent = '请填写当前表单中的必填项';
  } else {
    msg.className = 'form-msg';
    msg.textContent = '';
  }
});

$('op-form').onsubmit = async (e) => {
  e.preventDefault();
  const form = e.target;
  if (!form.checkValidity()) {
    form.reportValidity();
    return;
  }
  const fd = new FormData(form);
  const body = Object.fromEntries(fd.entries());
  const msg = $('form-msg');
  const submitBtn = form.querySelector('button[type="submit"]');
  msg.className = 'form-msg';
  msg.textContent = '提交中…';
  submitBtn.disabled = true;
  const shipId = body.shipment_id;
  const routes = {
    shipment: { path: '/api/shipments', method: 'POST', clean: (b) => ({ ...b, weight_kg: Number(b.weight_kg) }), ok: (b) => `运单 ${b.tracking_no} 创建成功` },
    dispatch: { path: '/api/dispatch', method: 'POST', clean: (b) => ({ ...b, estimated_hours: Number(b.estimated_hours || 1) }), ok: (b) => `已指派 ${b.driver}（${b.shipment_id}）` },
    event: { path: `/api/shipments/${encodeURIComponent(shipId)}/events`, method: 'POST', clean: (b) => { const o = { ...b }; delete o.shipment_id; return o; }, ok: (b) => `已为 ${shipId} 追加「${b.step}」溯源` },
  };
  const cfg = routes[state.tab];
  try {
    const payload = cfg.clean(body);
    Object.keys(payload).forEach((k) => { if (payload[k] === '') delete payload[k]; });
    await api(cfg.path, { method: cfg.method, body: JSON.stringify(payload) });
    msg.className = 'form-msg';
    msg.textContent = `提交成功：${cfg.ok(payload)}`;
    form.reset();
    syncFormFields();
    refresh();
  } catch (err) {
    msg.className = 'form-msg error';
    msg.textContent = `提交失败：${err.message}`;
  } finally {
    submitBtn.disabled = false;
  }
};

syncFormFields();

let toastTimer = null;
function showToast(text, isError = false) {
  const el = $('toast');
  el.textContent = text;
  el.className = 'toast' + (isError ? ' error' : '');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add('hidden'), 3200);
}

function closeConfirm() { $('confirm-mask').classList.add('hidden'); }

function askDeleteDispatch(btn) {
  if (currentUser().role !== 'admin') { showToast('仅管理员可删除调度单', true); return; }
  const id = Number(btn.dataset.delDispatch);
  const shipmentId = btn.dataset.shipmentId || '';
  const driver = btn.dataset.driver || '';
  $('confirm-text').textContent = `确定删除运单 ${shipmentId}（司机 ${driver}）的调度单 #${id} 吗？删除后该运单的指派信息将恢复为未调度。`;
  $('confirm-mask').classList.remove('hidden');
  $('confirm-ok').onclick = async () => {
    const okBtn = $('confirm-ok');
    okBtn.disabled = true;
    okBtn.textContent = '删除中…';
    try {
      const res = await api(`/api/dispatch/${id}`, { method: 'DELETE' });
      closeConfirm();
      showToast(res.message || `已删除调度单 #${id}`);
      refresh();
    } catch (err) {
      closeConfirm();
      showToast(`删除失败：${err.message}`, true);
    } finally {
      okBtn.disabled = false;
      okBtn.textContent = '确认删除';
    }
  };
}

$('dispatch-rows').addEventListener('click', (e) => {
  const btn = e.target.closest('[data-del-dispatch]');
  if (btn) askDeleteDispatch(btn);
});
$('confirm-cancel').onclick = closeConfirm;
$('confirm-mask').onclick = (e) => { if (e.target === $('confirm-mask')) closeConfirm(); };

$('btn-refresh').onclick = refreshNow;
$('btn-logout').onclick = async () => {
  try { await api('/api/auth/logout', { method: 'POST' }); } catch { /* 忽略网络异常，直接清理本地会话 */ }
  goLogin();
};
window.addEventListener('resize', () => { if (state.selectedDevice) loadChart(state.selectedDevice); });

async function bootstrap() {
  if (!localStorage.getItem(TOKEN_KEY)) { goLogin(); return; }
  try {
    const user = await api('/api/auth/me');
    localStorage.setItem(USER_KEY, JSON.stringify(user));
    $('user-chip').textContent = `${user.display_name}（${user.username}）`;
  } catch {
    return; // api() 已跳转到登录页
  }
  refresh();
  setInterval(refresh, 5000);
}
bootstrap();
