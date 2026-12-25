// ── History Chart Section (kept contiguous for test_history_dashboard.js) ──
function _histEscJsAttr(value) {
  if (typeof escapeJsAttr === 'function') return escapeJsAttr(value);
  return String(value ?? '')
    .replace(/\\/g, '\\\\')
    .replace(/'/g, "\\'")
    .replace(/\r/g, '\\r')
    .replace(/\n/g, '\\n')
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029')
    .replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
}

function closeHistory() {
  if (historyRequest) historyRequest.abort();
  historyRequest = null;
  _historyInteractiveState = null;
  const overlay = document.getElementById('history-overlay');
  if (overlay) overlay.classList.remove('open');
}

var historyDataCache = null;
var historyGpuFilter = 'all';
var historyHiddenSeries = new Set();
var historyProcQuery = '';
var _historyInteractiveState = null;

function closeHistoryOnBackdrop(event) {
  if (typeof _overlayMouseDown !== 'undefined' && _overlayMouseDown && event.target.id === 'history-overlay') closeHistory();
  if (typeof _overlayMouseDown !== 'undefined') _overlayMouseDown = false;
}

function _historyAvailableHosts() {
  const seen = new Set();
  const list = [];
  if (typeof lastData !== 'undefined' && lastData && Array.isArray(lastData.hosts)) {
    lastData.hosts.forEach(h => {
      if (h && h.alias && !seen.has(h.alias)) {
        seen.add(h.alias);
        list.push(h.alias);
      }
    });
  }
  if (typeof serverConfigs !== 'undefined' && Array.isArray(serverConfigs)) {
    serverConfigs.forEach(h => {
      if (h && h.alias && h.enabled !== false && !seen.has(h.alias)) {
        seen.add(h.alias);
        list.push(h.alias);
      }
    });
  }
  if (historyHost && !seen.has(historyHost)) list.unshift(historyHost);
  return list;
}

function _syncHistoryHostSelect() {
  const sel = document.getElementById('history-host-select');
  if (!sel) return;
  const hosts = _historyAvailableHosts();
  sel.innerHTML = hosts.map(a => `<option value="${escapeHtml(a)}" ${a === historyHost ? 'selected' : ''}>${escapeHtml(a)}</option>`).join('');
}

function stepHistoryHost(delta) {
  const hosts = _historyAvailableHosts();
  if (hosts.length <= 1) return;
  const cur = Math.max(0, hosts.indexOf(historyHost));
  const next = (cur + delta + hosts.length) % hosts.length;
  openHistory(hosts[next]);
}

function setHistoryRange(range) {
  historyRange = ['1h', '6h', '24h', '3d', '7d'].includes(range) ? range : '1h';
  if (document.querySelectorAll) {
    document.querySelectorAll('.history-range').forEach(btn => {
      if (btn.classList && btn.classList.contains && (btn.classList.contains('cluster-range') || btn.classList.contains('events-range'))) {
        return;
      }
      btn.classList.toggle('active', btn.dataset.range === historyRange);
    });
  }
  if (historyHost) loadHistory(historyHost);
}

function setHistoryGpuFilter(val) {
  historyGpuFilter = val || 'all';
  if (historyDataCache) renderHistory(historyDataCache);
}

function toggleHistorySeries(key) {
  if (historyHiddenSeries.has(key)) historyHiddenSeries.delete(key);
  else historyHiddenSeries.add(key);
  if (historyDataCache) renderHistory(historyDataCache);
}

function setHistoryProcQuery(val, rerenderFull = false) {
  historyProcQuery = String(val || '');
  if (rerenderFull && historyDataCache) {
    renderHistory(historyDataCache);
    return;
  }
  const wrap = document.getElementById('history-proc-tbody');
  const countEl = document.getElementById('history-proc-count');
  if (wrap && historyDataCache) {
    const {rowsHtml, matchedCount} = _buildHistoryProcRows(historyDataCache.sessions || [], historyDataCache._maxT || (Date.now() / 1000));
    wrap.innerHTML = rowsHtml;
    if (countEl) countEl.textContent = `共 ${matchedCount} 条进程记录`;
  }
}

function openHistory(alias) {
  if (historyHost !== alias) {
    historyGpuFilter = 'all';
    historyProcQuery = '';
  }
  historyHost = alias;
  const overlay = document.getElementById('history-overlay');
  const title = document.getElementById('history-title');
  const subtitle = document.getElementById('history-subtitle');
  const chart = document.getElementById('history-chart');
  const host = (typeof lastData !== 'undefined' && lastData && lastData.hosts) ? lastData.hosts.find(h => h.alias === alias) : null;
  if (title) title.textContent = '历史监控中心';
  if (subtitle) subtitle.textContent = host ? `${host.user}@${host.hostname || alias}${host.zone ? ' · ' + host.zone : ''} · 保留 7 天` : '采样数据保留 7 天。';
  _syncHistoryHostSelect();
  if (chart) chart.innerHTML = '<div class="history-empty">正在加载历史…</div>';
  if (overlay && overlay.classList && overlay.classList.add) overlay.classList.add('open');
  setHistoryRange(historyRange);
}

async function loadHistory(alias) {
  if (historyRequest) historyRequest.abort();
  const controller = new AbortController();
  historyRequest = controller;
  const range = historyRange;
  const chart = document.getElementById('history-chart');
  if (chart) chart.innerHTML = '<div class="history-empty">正在加载历史…</div>';
  try {
    const resp = await fetch(`/api/history?host=${encodeURIComponent(alias)}&range=${encodeURIComponent(range)}`, {signal: controller.signal});
    const data = await resp.json();
    if (historyRequest !== controller) return;
    if (!resp.ok) throw new Error(data.error || '历史请求失败');
    historyDataCache = data;
    renderHistory(data);
  } catch (e) {
    if (e.name === 'AbortError' || historyRequest !== controller) return;
    if (chart) chart.innerHTML = `<div class="history-empty">历史加载失败：${escapeHtml(e.message)}</div>`;
  } finally {
    if (historyRequest === controller) historyRequest = null;
  }
}

function formatHistoryTime(ts) {
  const d = new Date(ts * 1000);
  if (historyRange === '7d' || historyRange === '3d' || historyRange === '24h') {
    return d.toLocaleString([], {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'});
  }
  return d.toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
}

function formatHistoryTooltipTime(ts) {
  return new Date(ts * 1000).toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function _historyDurationStr(secs) {
  const s = Math.max(0, Math.floor(secs || 0));
  if (s >= 86400) return `${Math.floor(s / 86400)}d${Math.floor((s % 86400) / 3600)}h`;
  if (s >= 3600) return `${Math.floor(s / 3600)}h${Math.floor((s % 3600) / 60)}m`;
  if (s >= 60) return `${Math.floor(s / 60)}m`;
  return `${s}s`;
}

function historyGpuColor(index) {
  return `hsl(${((190 + Number(index) * 137.508) % 360).toFixed(1)}, 80%, 63%)`;
}

function historyUserColor(user) {
  const str = String(user || 'unknown');
  let hash = 0;
  for (let i = 0; i < str.length; i++) hash = ((hash << 5) - hash + str.charCodeAt(i)) | 0;
  const hue = ((hash % 360) + 360) % 360;
  return `hsl(${hue}, 72%, 58%)`;
}

function _isValidGpuIdxKey(k) {
  return /^(0|[1-9]\d*)$/.test(k) && Number.isSafeInteger(Number(k));
}

function historyDiscoverGpuIndices(points, sessions, hostMeta) {
  const indices = new Set();
  const mapFields = ['gpu_utils_pct', 'gpu_mem_used_mb', 'gpu_temperatures_c', 'gpu_power_w', 'gpu_fan_pct', 'gpu_users'];
  (points || []).forEach(p => {
    mapFields.forEach(f => {
      const obj = p && p[f];
      if (obj && typeof obj === 'object') {
        Object.keys(obj).forEach(k => { if (_isValidGpuIdxKey(k)) indices.add(String(k)); });
      }
    });
  });
  (sessions || []).forEach(s => {
    if (s && s.gpu_index !== undefined && _isValidGpuIdxKey(String(s.gpu_index))) {
      indices.add(String(s.gpu_index));
    }
  });
  if (hostMeta && hostMeta.gpus && typeof hostMeta.gpus === 'object') {
    Object.keys(hostMeta.gpus).forEach(k => { if (_isValidGpuIdxKey(k)) indices.add(String(k)); });
  }
  return Array.from(indices).sort((a, b) => Number(a) - Number(b));
}

function historyValue(point, key) {
  if (!point) return NaN;
  let raw;
  let disallowNegative = false;
  if (key.startsWith('gpu_temp:')) {
    raw = (point.gpu_temperatures_c || {})[key.slice(9)];
    disallowNegative = true;
  } else if (key.startsWith('gpu_util:')) {
    raw = (point.gpu_utils_pct || {})[key.slice(9)];
    disallowNegative = true;
  } else if (key.startsWith('gpu_mem_gb:')) {
    const mb = (point.gpu_mem_used_mb || {})[key.slice(11)];
    if (mb === null || mb === undefined || mb === '') return NaN;
    const n = Number(mb);
    return (!Number.isFinite(n) || n < 0) ? NaN : (n / 1024);
  } else if (key.startsWith('gpu_power:')) {
    raw = (point.gpu_power_w || {})[key.slice(10)];
    disallowNegative = true;
  } else if (key.startsWith('gpu_fan:')) {
    raw = (point.gpu_fan_pct || {})[key.slice(8)];
    disallowNegative = true;
  } else {
    raw = point[key];
  }
  if (raw === null || raw === undefined || raw === '') return NaN;
  const number = Number(raw);
  if (!Number.isFinite(number)) return NaN;
  return (disallowNegative && number < 0) ? NaN : number;
}

function historyPanels(points, gpuFilter = 'all', hostMeta = null) {
  const allIndices = historyDiscoverGpuIndices(points, [], hostMeta);
  const targetIndices = (gpuFilter && gpuFilter !== 'all' && allIndices.includes(String(gpuFilter)))
    ? [String(gpuFilter)]
    : allIndices;

  const hasAnyValid = defs => defs.filter(def => points.some(p => Number.isFinite(historyValue(p, def.key))));
  const panels = [];

  // 1. GPU Utilization (%)
  let utilDefs = hasAnyValid(targetIndices.map(idx => ({
    key: `gpu_util:${idx}`,
    label: `GPU ${idx} 利用率`,
    shortLabel: `GPU ${idx}`,
    color: historyGpuColor(idx),
    unit: '%',
  })));
  if (utilDefs.length) {
    if (gpuFilter === 'all' && utilDefs.length > 1 && points.some(p => Number.isFinite(historyValue(p, 'gpu_util_avg')))) {
      utilDefs.push({key: 'gpu_util_avg', label: '整机平均利用率', shortLabel: '整机均值', color: '#94a3b8', unit: '%', dashed: true});
    }
  } else if (gpuFilter === 'all') {
    utilDefs = hasAnyValid([{key: 'gpu_util_avg', label: 'GPU 利用率', shortLabel: 'GPU 平均', color: '#60a5fa', unit: '%'}]);
  }
  if (utilDefs.length) {
    panels.push({id: 'gpu_util', title: 'GPU 算力利用率', unit: '%', yMin: 0, yMax: 100, decimals: 1, series: utilDefs});
  }

  // 2. GPU Memory Usage (GB, or legacy free %)
  const memDefs = hasAnyValid(targetIndices.map(idx => ({
    key: `gpu_mem_gb:${idx}`,
    label: `GPU ${idx} 显存`,
    shortLabel: `GPU ${idx}`,
    color: historyGpuColor(idx),
    unit: ' GB',
  })));
  if (memDefs.length) {
    let maxCapGb = 0;
    targetIndices.forEach(idx => {
      const metaMb = hostMeta && hostMeta.gpus && hostMeta.gpus[idx] && hostMeta.gpus[idx].memory_total_mb;
      if (metaMb > 0) maxCapGb = Math.max(maxCapGb, metaMb / 1024);
    });
    points.forEach(p => {
      targetIndices.forEach(idx => {
        const totMb = (p.gpu_mem_total_mb || {})[idx];
        if (totMb > 0) maxCapGb = Math.max(maxCapGb, totMb / 1024);
        const usedGb = historyValue(p, `gpu_mem_gb:${idx}`);
        if (Number.isFinite(usedGb)) maxCapGb = Math.max(maxCapGb, usedGb);
      });
    });
    const niceMaxGb = maxCapGb > 0 ? Math.max(4, Math.ceil(maxCapGb / 4) * 4) : 24;
    panels.push({id: 'gpu_mem', title: 'GPU 已用显存', unit: 'GB', yMin: 0, yMax: niceMaxGb, decimals: 1, series: memDefs});
  } else if (gpuFilter === 'all') {
    const legacyMem = hasAnyValid([{key: 'gpu_memory_free_pct', label: 'GPU 空闲显存（旧记录）', shortLabel: 'GPU 空闲', color: '#22c55e', unit: '%'}]);
    if (legacyMem.length) {
      panels.push({id: 'gpu_mem', title: 'GPU 空闲显存', unit: '%', yMin: 0, yMax: 100, decimals: 1, series: legacyMem});
    }
  }

  // 3. GPU Temperature (°C)
  const perGpuTempAll = hasAnyValid(allIndices.map(idx => ({
    key: `gpu_temp:${idx}`,
    label: `GPU ${idx} 温度`,
    shortLabel: `GPU ${idx}`,
    color: historyGpuColor(idx),
    unit: '°C',
  })));
  let tempDefs = perGpuTempAll.filter(d => gpuFilter === 'all' || d.key === `gpu_temp:${gpuFilter}`);
  if (!perGpuTempAll.length && gpuFilter === 'all') {
    tempDefs = hasAnyValid([
      {key: 'gpu_temp_avg_c', label: 'GPU 平均温度（旧记录）', shortLabel: '平均温度（旧记录）', color: '#22d3ee', unit: '°C'},
      {key: 'gpu_temp_max_c', label: 'GPU 最高温度（旧记录）', shortLabel: '最高温度（旧记录）', color: '#fb923c', unit: '°C'},
    ]);
  }
  if (tempDefs.length) {
    let tempMax = 100;
    points.forEach(p => {
      tempDefs.forEach(def => {
        const v = historyValue(p, def.key);
        if (Number.isFinite(v)) tempMax = Math.max(tempMax, Math.ceil(v / 20) * 20);
      });
    });
    panels.push({
      id: 'gpu_temp',
      title: 'GPU 温度',
      unit: '°C',
      yMin: 0,
      yMax: tempMax,
      decimals: 1,
      refLine: {value: 85, label: '85°C 警戒', color: 'rgba(248, 113, 113, 0.55)'},
      series: tempDefs,
    });
  }

  // 4. GPU Power Draw (W)
  const powerDefs = hasAnyValid(targetIndices.map(idx => ({
    key: `gpu_power:${idx}`,
    label: `GPU ${idx} 功率`,
    shortLabel: `GPU ${idx}`,
    color: historyGpuColor(idx),
    unit: ' W',
  })));
  if (powerDefs.length) {
    let maxPowerW = 100;
    let cardLimitW = null;
    targetIndices.forEach(idx => {
      const lim = hostMeta && hostMeta.gpus && hostMeta.gpus[idx] && hostMeta.gpus[idx].power_limit_w;
      if (lim > 0) {
        maxPowerW = Math.max(maxPowerW, lim);
        cardLimitW = cardLimitW === null ? lim : (cardLimitW === lim ? lim : undefined);
      }
    });
    points.forEach(p => {
      targetIndices.forEach(idx => {
        const lim = (p.gpu_power_limit_w || {})[idx];
        if (lim > 0) {
          maxPowerW = Math.max(maxPowerW, lim);
          if (cardLimitW === null) cardLimitW = lim;
        }
        const pw = historyValue(p, `gpu_power:${idx}`);
        if (Number.isFinite(pw)) maxPowerW = Math.max(maxPowerW, pw);
      });
    });
    const nicePowerMax = Math.max(100, Math.ceil(maxPowerW / 50) * 50);
    panels.push({
      id: 'gpu_power',
      title: 'GPU 实时功率',
      unit: 'W',
      yMin: 0,
      yMax: nicePowerMax,
      decimals: 0,
      refLine: (typeof cardLimitW === 'number' && cardLimitW > 0)
        ? {value: cardLimitW, label: `功耗上限 ${Math.round(cardLimitW)}W`, color: 'rgba(250, 204, 21, 0.45)'}
        : null,
      series: powerDefs,
    });
  }

  // 5. GPU Fan Speed (%) — shown automatically only when fan sensors exist
  const fanDefs = hasAnyValid(targetIndices.map(idx => ({
    key: `gpu_fan:${idx}`,
    label: `GPU ${idx} 风扇`,
    shortLabel: `GPU ${idx}`,
    color: historyGpuColor(idx),
    unit: '%',
  })));
  if (fanDefs.length) {
    panels.push({id: 'gpu_fan', title: 'GPU 风扇转速', unit: '%', yMin: 0, yMax: 100, decimals: 0, compact: true, series: fanDefs});
  }

  // 6. Host System Resources (CPU / Memory / Disk %)
  const sysDefs = hasAnyValid([
    {key: 'cpu_pct', label: 'CPU', shortLabel: 'CPU', color: '#f59e0b', unit: '%'},
    {key: 'memory_pct', label: '内存', shortLabel: '内存', color: '#a78bfa', unit: '%'},
    {key: 'disk_pct', label: '硬盘', shortLabel: '硬盘', color: '#f87171', unit: '%'},
  ]);
  if (sysDefs.length) {
    panels.push({id: 'system', title: '主机系统资源 (CPU / 内存 / 监控盘)', unit: '%', yMin: 0, yMax: 100, decimals: 1, compact: true, series: sysDefs});
  }

  return panels;
}

function historySeries(points) {
  const seen = new Set();
  const flat = [];
  historyPanels(points, 'all', null).forEach(panel => {
    panel.series.forEach(def => {
      if (!seen.has(def.key)) {
        seen.add(def.key);
        flat.push(def);
      }
    });
  });
  return flat;
}

function _computeUserGpuHours(sessions, windowStart, windowEnd, gpuFilter) {
  // Group intervals by (user, gpu_index) and merge overlapping ranges to avoid double-counting multi-process workers
  const byUserGpu = new Map();
  (sessions || []).forEach(s => {
    if (!s || (gpuFilter !== 'all' && String(s.gpu_index) !== String(gpuFilter))) return;
    const fs = Number(s.first_seen) || 0;
    const ls = Math.max(fs, Number(s.last_seen) || fs);
    if (ls < windowStart || fs > windowEnd) return;
    const a = Math.max(windowStart, fs);
    const b = Math.min(windowEnd, ls);
    if (fs < ls && b <= a) return;
    const u = s.user || 'unknown';
    const k = `${u}||${s.gpu_index}`;
    if (!byUserGpu.has(k)) byUserGpu.set(k, {user: u, intervals: []});
    byUserGpu.get(k).intervals.push([a, b]);
  });

  const secondsByUser = new Map();
  byUserGpu.forEach(({user, intervals}) => {
    intervals.sort((x, y) => x[0] - y[0]);
    let total = 0;
    let curStart = intervals[0][0], curEnd = intervals[0][1];
    for (let i = 1; i < intervals.length; i++) {
      const [s, e] = intervals[i];
      if (s <= curEnd + 60) {
        curEnd = Math.max(curEnd, e);
      } else {
        total += Math.max(30, curEnd - curStart);
        curStart = s;
        curEnd = e;
      }
    }
    total += Math.max(30, curEnd - curStart);
    secondsByUser.set(user, (secondsByUser.get(user) || 0) + total);
  });

  return Array.from(secondsByUser.entries())
    .map(([user, secs]) => ({user, hours: secs / 3600}))
    .sort((a, b) => b.hours - a.hours);
}

function _buildHistoryProcRows(sessions, refMaxTs) {
  const q = (historyProcQuery || '').trim().toLowerCase();
  const filtered = (sessions || []).filter(s => {
    if (historyGpuFilter !== 'all' && String(s.gpu_index) !== String(historyGpuFilter)) return false;
    if (!q) return true;
    return [s.user, s.command, String(s.pid), 'gpu ' + s.gpu_index, 'gpu' + s.gpu_index]
      .some(v => String(v || '').toLowerCase().includes(q));
  });
  if (!filtered.length) {
    return {
      matchedCount: 0,
      rowsHtml: `<tr><td colspan="5" style="text-align:center;color:var(--text-subtle);padding:24px 12px">${
        (sessions && sessions.length) ? '没有符合筛选条件的历史进程' : '该时间窗口内暂无记录到的 GPU 用户进程（新采集到的运行进程将自动归档显示）'
      }</td></tr>`,
    };
  }
  const rowsHtml = filtered.slice(0, 200).map(s => {
    const isActive = (refMaxTs - Number(s.last_seen || 0)) <= 95;
    const dur = Math.max(1, (Number(s.last_seen) || 0) - (Number(s.first_seen) || 0));
    const startStr = formatHistoryTime(s.first_seen);
    const endStr = isActive ? '运行中' : formatHistoryTime(s.last_seen);
    const statusDot = isActive
      ? '<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--success-text);margin-right:5px"></span>'
      : '';
    const peakGb = s.peak_mem_mb >= 1024 ? `${(s.peak_mem_mb / 1024).toFixed(1)} GB` : `${Math.round(s.peak_mem_mb || 0)} MB`;
    const cmd = s.command || '(未记录命令)';
    const cmdJs = _histEscJsAttr(cmd);
    const uColor = historyUserColor(s.user);
    return `
      <tr>
        <td style="white-space:nowrap">
          <div style="font-weight:600;color:${isActive ? 'var(--success-text)' : 'var(--text)'}">${statusDot}${escapeHtml(startStr)} → ${escapeHtml(endStr)}</div>
          <div style="font-size:11px;color:var(--text-subtle)">持续 ${_historyDurationStr(dur)}</div>
        </td>
        <td style="white-space:nowrap"><span class="meta-tag">GPU ${escapeHtml(s.gpu_index)}</span></td>
        <td style="white-space:nowrap">
          <span style="display:inline-flex;align-items:center;gap:5px;font-weight:700;color:var(--text-strong)">
            <span class="history-dot" style="background:${uColor}"></span>${escapeHtml(s.user)}
          </span>
          <span style="font-size:11px;color:var(--text-subtle);margin-left:4px">PID ${escapeHtml(s.pid)}</span>
        </td>
        <td style="white-space:nowrap;font-weight:600">${peakGb}</td>
        <td>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
            <div class="history-cmd-cell" data-tip="${escapeHtml(cmd)}">${escapeHtml(cmd)}</div>
            ${s.command ? `<button type="button" class="btn-tiny" style="flex-shrink:0" onclick="if(typeof copyAddressValue==='function') copyAddressValue('${cmdJs}', '进程命令')">复制</button>` : ''}
          </div>
        </td>
      </tr>
    `;
  }).join('');
  return {matchedCount: filtered.length, rowsHtml};
}

function _formatInstantUsersAtPoint(point, gpuFilter) {
  const map = point && point.gpu_users;
  if (!map || typeof map !== 'object') return '';
  const parts = [];
  Object.keys(map).sort((a, b) => Number(a) - Number(b)).forEach(idx => {
    if (gpuFilter !== 'all' && String(idx) !== String(gpuFilter)) return;
    const arr = map[idx];
    if (!Array.isArray(arr) || !arr.length) return;
    const desc = arr.map(it => `${it.u}${it.c ? '(' + it.c + ')' : ''}`).join(', ');
    parts.push(`GPU ${idx}: ${desc}`);
  });
  return parts.join(' · ');
}

function _extractHistoryPointerCoords(event) {
  if (!event) return null;
  const src = (event.touches && event.touches[0]) || (event.changedTouches && event.changedTouches[0]) || event;
  const cx = Number(src.clientX);
  const cy = Number(src.clientY);
  if (!Number.isFinite(cx) || !Number.isFinite(cy)) return null;
  return {clientX: cx, clientY: cy};
}

function updateHistoryHover(event, panelId) {
  const st = _historyInteractiveState;
  if (!st || !st.points.length) return;
  const coords = _extractHistoryPointerCoords(event);
  if (!coords) return;
  const svg = document.getElementById(`history-svg-${panelId}`);
  if (!svg || !svg.getScreenCTM) return;
  const matrix = svg.getScreenCTM();
  if (!matrix) return;
  const pt = svg.createSVGPoint();
  pt.x = coords.clientX;
  pt.y = coords.clientY;
  const svgPt = pt.matrixTransform(matrix.inverse());
  const svgX = Math.max(st.left, Math.min(st.width - st.right, svgPt.x));

  let best = st.points[0];
  let bestDist = Infinity;
  st.points.forEach(p => {
    const dist = Math.abs(st.xFor(p.timestamp) - svgX);
    if (dist < bestDist) {
      best = p;
      bestDist = dist;
    }
  });

  const x = st.xFor(best.timestamp);
  // Synchronize crosshair across EVERY rendered panel!
  st.panels.forEach(pInfo => {
    const g = document.getElementById(`history-hover-group-${pInfo.id}`);
    const ln = document.getElementById(`history-hover-line-${pInfo.id}`);
    const dots = document.getElementById(`history-hover-dots-${pInfo.id}`);
    if (g) g.style.opacity = '1';
    if (ln) {
      ln.setAttribute('x1', x.toFixed(1));
      ln.setAttribute('x2', x.toFixed(1));
    }
    if (dots) {
      dots.innerHTML = pInfo.visibleSeries.map(def => {
        const val = historyValue(best, def.key);
        if (!Number.isFinite(val)) return '';
        return `<circle cx="${x.toFixed(1)}" cy="${pInfo.yFor(val).toFixed(1)}" r="4" fill="${def.color}" stroke="var(--surface)" stroke-width="1.8"></circle>`;
      }).join('');
    }
    const tip = document.getElementById(`history-tooltip-${pInfo.id}`);
    if (tip && pInfo.id !== panelId) tip.style.display = 'none';
  });

  // Show rich tooltip on the actively hovered panel
  const activePanel = st.panels.find(p => p.id === panelId);
  const tooltip = document.getElementById(`history-tooltip-${panelId}`);
  const wrap = document.getElementById(`history-wrap-${panelId}`);
  if (activePanel && tooltip && wrap) {
    const rows = activePanel.visibleSeries.map(def => {
      const val = historyValue(best, def.key);
      if (!Number.isFinite(val)) return '';
      let extra = '';
      if (panelId === 'system') {
        if (def.key === 'cpu_pct' && best.cpu_load1 != null) extra = ` (Load ${best.cpu_load1})`;
        else if (def.key === 'memory_pct' && best.memory_used_gb != null) extra = ` (${best.memory_used_gb}/${best.memory_total_gb}G)`;
        else if (def.key === 'disk_pct' && best.disk_free_gb != null) extra = ` (空 ${best.disk_free_gb}G)`;
      }
      return `<div class="history-tooltip-row">
        <span class="history-tooltip-label"><span class="history-dot" style="background:${def.color}"></span>${escapeHtml(def.shortLabel || def.label)}</span>
        <strong>${val.toFixed(activePanel.decimals)}${def.unit}${escapeHtml(extra)}</strong>
      </div>`;
    }).join('');
    const procHint = _formatInstantUsersAtPoint(best, historyGpuFilter);
    const procHtml = procHint
      ? `<div style="margin-top:5px;padding-top:5px;border-top:1px solid var(--border);font-size:11px;color:var(--local-text)">&#128100; ${escapeHtml(procHint)}</div>`
      : '';
    tooltip.innerHTML = `<div class="history-tooltip-title">${formatHistoryTooltipTime(best.timestamp)}</div>${rows}${procHtml}`;
    tooltip.style.display = 'block';

    const rect = wrap.getBoundingClientRect();
    const tw = tooltip.offsetWidth || 190;
    const th = tooltip.offsetHeight || 110;
    let lx = coords.clientX - rect.left + 14;
    let ty = coords.clientY - rect.top + 10;
    if (lx + tw > rect.width - 6) lx = coords.clientX - rect.left - tw - 14;
    if (ty + th > rect.height - 6) ty = Math.max(4, rect.height - th - 6);
    tooltip.style.left = Math.max(6, lx) + 'px';
    tooltip.style.top = Math.max(4, ty) + 'px';
  }

  // Update sticky inspector bar
  const inspector = document.getElementById('history-inspector-bar');
  if (inspector) {
    const who = _formatInstantUsersAtPoint(best, historyGpuFilter);
    const pwrStr = best.gpu_power_total_w != null ? ` · 整机显卡功耗 ${Math.round(best.gpu_power_total_w)}W` : '';
    inspector.innerHTML = `
      <span><strong style="color:var(--text-strong)">&#128338; ${formatHistoryTooltipTime(best.timestamp)}</strong>${escapeHtml(pwrStr)}</span>
      <span style="color:${who ? 'var(--local-text)' : 'var(--text-subtle)'};font-weight:${who ? '600' : '400'}">${
        who ? '当时占用：' + escapeHtml(who) : '该时刻无活跃用户 GPU 进程快照'
      }</span>
    `;
  }
}

function hideHistoryHover() {
  const st = _historyInteractiveState;
  if (!st) return;
  st.panels.forEach(pInfo => {
    const g = document.getElementById(`history-hover-group-${pInfo.id}`);
    const tip = document.getElementById(`history-tooltip-${pInfo.id}`);
    if (g) g.style.opacity = '0';
    if (tip) tip.style.display = 'none';
  });
}

function renderHistory(data) {
  const chart = document.getElementById('history-chart');
  if (!chart) return;
  historyDataCache = data;
  const points = (data && data.points) || [];
  const sessions = (data && data.sessions) || [];
  const hostMeta = (data && data.host_meta) || null;

  if (!points.length && !sessions.length) {
    chart.innerHTML = '<div class="history-empty">暂无历史数据，将在下次刷新采样后显示。</div>';
    return;
  }

  const validPoints = points.filter(p => Number.isFinite(historyValue(p, 'timestamp')));
  const allIndices = historyDiscoverGpuIndices(validPoints, sessions, hostMeta);
  if (historyGpuFilter !== 'all' && !allIndices.includes(String(historyGpuFilter))) {
    historyGpuFilter = 'all';
  }

  const panels = historyPanels(validPoints, historyGpuFilter, hostMeta);
  if (!panels.length && !sessions.length) {
    chart.innerHTML = '<div class="history-empty">该主机已有历史数据，但未记录已启用的数值指标。</div>';
    return;
  }

  // Time bounds across points & sessions
  const times = validPoints.map(p => Number(p.timestamp));
  sessions.forEach(s => {
    if (Number.isFinite(Number(s.last_seen))) times.push(Number(s.last_seen));
  });
  if (!times.length) {
    chart.innerHTML = '<div class="history-empty">历史数据缺少时间戳。</div>';
    return;
  }
  const rangeSecsMap = {'1h': 3600, '6h': 21600, '24h': 86400, '3d': 259200, '7d': 604800};
  const maxT = Math.max(...times);
  const minT = validPoints.length >= 2
    ? Math.min(...validPoints.map(p => Number(p.timestamp)))
    : Math.min(...times, maxT - (rangeSecsMap[historyRange] || 3600));
  const span = Math.max(maxT - minT, 1);
  data._maxT = maxT;

  // Update header subtitle with point count
  const subtitle = document.getElementById('history-subtitle');
  if (subtitle && data.host) {
    const hUser = hostMeta && hostMeta.user ? `${hostMeta.user}@` : '';
    const hHost = (hostMeta && hostMeta.hostname) || data.host;
    const zPart = hostMeta && hostMeta.zone ? ` · ${hostMeta.zone}` : '';
    subtitle.textContent = `${hUser}${hHost}${zPart} · 当前范围 ${validPoints.length} 个采样点`;
  }

  // Compute KPI summary over selected GPU filter
  let utilSum = 0, utilCnt = 0, utilPeak = null;
  let memPeakGb = null;
  let tempPeak = null, fanPeak = null;
  let powerSum = 0, powerCnt = 0, powerPeak = null;
  let okCnt = 0;

  validPoints.forEach(p => {
    if (!p.status || p.status === 'ok' || p.status === 'no_gpu') okCnt++;
    const checkIndices = historyGpuFilter === 'all' ? allIndices : [String(historyGpuFilter)];
    if (checkIndices.length) {
      let stepPower = 0, hasStepPower = false;
      checkIndices.forEach(idx => {
        const u = historyValue(p, `gpu_util:${idx}`);
        if (Number.isFinite(u)) { utilSum += u; utilCnt++; utilPeak = utilPeak === null ? u : Math.max(utilPeak, u); }
        const m = historyValue(p, `gpu_mem_gb:${idx}`);
        if (Number.isFinite(m)) { memPeakGb = memPeakGb === null ? m : Math.max(memPeakGb, m); }
        const t = historyValue(p, `gpu_temp:${idx}`);
        if (Number.isFinite(t)) { tempPeak = tempPeak === null ? t : Math.max(tempPeak, t); }
        const fn = historyValue(p, `gpu_fan:${idx}`);
        if (Number.isFinite(fn)) { fanPeak = fanPeak === null ? fn : Math.max(fanPeak, fn); }
        const pw = historyValue(p, `gpu_power:${idx}`);
        if (Number.isFinite(pw)) { stepPower += pw; hasStepPower = true; }
      });
      if (hasStepPower) {
        powerSum += stepPower;
        powerCnt++;
        powerPeak = powerPeak === null ? stepPower : Math.max(powerPeak, stepPower);
      }
    }
    if (utilCnt === 0 && historyGpuFilter === 'all') {
      const ua = historyValue(p, 'gpu_util_avg');
      if (Number.isFinite(ua)) { utilSum += ua; utilCnt++; utilPeak = utilPeak === null ? ua : Math.max(utilPeak, ua); }
    }
  });

  const userHours = _computeUserGpuHours(sessions, minT, maxT, historyGpuFilter);
  const totalGpuHours = userHours.reduce((s, x) => s + x.hours, 0);
  const onlinePct = validPoints.length ? Math.round((okCnt / validPoints.length) * 100) : 100;

  // GPU filter pills bar
  const gpuFilterHtml = allIndices.length > 0 ? `
    <div class="history-toolbar-row">
      <div class="history-gpu-pills">
        <span style="font-size:12px;color:var(--text-subtle);font-weight:600">视角切换：</span>
        <button type="button" class="history-gpu-pill${historyGpuFilter === 'all' ? ' active' : ''}" onclick="setHistoryGpuFilter('all')">全部显卡 (${allIndices.length})</button>
        ${allIndices.map(idx => {
          const gName = (hostMeta && hostMeta.gpus && hostMeta.gpus[idx] && hostMeta.gpus[idx].name) || '';
          return `<button type="button" class="history-gpu-pill${String(historyGpuFilter) === idx ? ' active' : ''}" onclick="setHistoryGpuFilter('${idx}')" ${gName ? `data-tip="${escapeHtml(gName)}"` : ''}>
            <span class="history-dot" style="background:${historyGpuColor(idx)}"></span>GPU ${idx}
          </button>`;
        }).join('')}
      </div>
      <div style="font-size:11.5px;color:var(--text-subtle)">点击任意图例标签可单独隐藏 / 恢复对应曲线</div>
    </div>
  ` : '';

  const kpiHtml = `
    <div class="history-kpi-grid">
      <div class="history-kpi-card">
        <div class="history-kpi-label">${historyGpuFilter === 'all' ? 'GPU 平均 / 峰值利用率' : `GPU ${historyGpuFilter} 平均 / 峰值利用率`}</div>
        <div class="history-kpi-val">${utilCnt ? `${(utilSum / utilCnt).toFixed(1)}%` : 'N/A'} <span style="font-size:13px;font-weight:600;color:var(--text-muted)">/ ${utilPeak !== null ? utilPeak.toFixed(0) + '%' : 'N/A'}</span></div>
        <div class="history-kpi-sub">在线采样率 ${onlinePct}%</div>
      </div>
      <div class="history-kpi-card">
        <div class="history-kpi-label">${historyGpuFilter === 'all' ? '单卡最高已用显存' : `GPU ${historyGpuFilter} 峰值显存`}</div>
        <div class="history-kpi-val">${memPeakGb !== null ? `${memPeakGb.toFixed(1)} GB` : 'N/A'}</div>
        <div class="history-kpi-sub">${allIndices.length ? `共 ${allIndices.length} 张加速器` : '显存水位'}</div>
      </div>
      <div class="history-kpi-card">
        <div class="history-kpi-label">温度峰值${fanPeak !== null ? ' · 风扇峰值' : ''}</div>
        <div class="history-kpi-val">${tempPeak !== null ? `${tempPeak.toFixed(0)}°C` : 'N/A'}${fanPeak !== null ? ` <span style="font-size:13px;color:var(--local-text)">· ${fanPeak.toFixed(0)}%</span>` : ''}</div>
        <div class="history-kpi-sub">${fanPeak !== null ? '含主动风扇转速传感器' : '散热监控'}</div>
      </div>
      <div class="history-kpi-card">
        <div class="history-kpi-label">${historyGpuFilter === 'all' ? '显卡总功耗 (均值 / 峰值)' : `GPU ${historyGpuFilter} 功耗 (均值 / 峰值)`}</div>
        <div class="history-kpi-val">${powerCnt ? `${Math.round(powerSum / powerCnt)}W` : 'N/A'}${powerPeak !== null ? ` <span style="font-size:13px;font-weight:600;color:var(--warning-text)">/ ${Math.round(powerPeak)}W</span>` : ''}</div>
        <div class="history-kpi-sub">${powerCnt ? '实时电表采样' : '设备未上报功耗或旧记录'}</div>
      </div>
      <div class="history-kpi-card">
        <div class="history-kpi-label">活跃用户 · 累计占用卡时</div>
        <div class="history-kpi-val">${userHours.length} 人 <span style="font-size:13px;font-weight:600;color:var(--local-text)">· ${totalGpuHours.toFixed(1)} 卡时</span></div>
        <div class="history-kpi-sub">归档进程 ${sessions.length} 条</div>
      </div>
    </div>
  `;

  // Render independent coordinate panels
  const width = 560, left = 42, right = 14, top = 16, bottom = 26;
  const plotW = width - left - right;
  const xFor = ts => left + ((Number(ts) - minT) / span) * plotW;
  const xTicks = [minT, minT + span * 0.25, minT + span * 0.5, minT + span * 0.75, maxT];
  const latest = validPoints[validPoints.length - 1] || {};

  const interactivePanels = [];
  const panelsHtml = panels.map((panel, pIdx) => {
    const height = panel.compact ? 160 : 185;
    const plotH = height - top - bottom;
    const ySpan = Math.max(panel.yMax - panel.yMin, 1);
    const yFor = val => top + (1 - Math.max(0, Math.min(panel.yMax - panel.yMin, Number(val) - panel.yMin)) / ySpan) * plotH;

    const visibleSeries = panel.series.filter(d => !historyHiddenSeries.has(d.key));
    interactivePanels.push({id: panel.id, yFor, decimals: panel.decimals, visibleSeries});

    const ySteps = [0, 0.25, 0.5, 0.75, 1].map(r => {
      const v = panel.yMin + r * ySpan;
      const y = yFor(v);
      const labelTxt = Number.isInteger(v) ? String(v) : v.toFixed(1);
      return `<line x1="${left}" y1="${y.toFixed(1)}" x2="${width - right}" y2="${y.toFixed(1)}" stroke="var(--border)" stroke-width="1"></line>
        <text x="${left - 7}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" fill="var(--text-subtle)" font-size="10.5">${labelTxt}</text>`;
    }).join('');

    const refHtml = (panel.refLine && panel.refLine.value > panel.yMin && panel.refLine.value <= panel.yMax)
      ? `<line x1="${left}" y1="${yFor(panel.refLine.value).toFixed(1)}" x2="${width - right}" y2="${yFor(panel.refLine.value).toFixed(1)}" stroke="${panel.refLine.color}" stroke-width="1.2" stroke-dasharray="4 3"></line>
         <text x="${width - right - 4}" y="${(yFor(panel.refLine.value) - 4).toFixed(1)}" text-anchor="end" fill="${panel.refLine.color}" font-size="9.5">${escapeHtml(panel.refLine.label)}</text>`
      : '';

    const xLabels = [xTicks[0], xTicks[2], xTicks[4]].map((ts, i) => {
      const x = i === 0 ? left : i === 2 ? width - right : xFor(ts);
      const anchor = i === 0 ? 'start' : i === 2 ? 'end' : 'middle';
      return `<text x="${x.toFixed(1)}" y="${height - 7}" text-anchor="${anchor}" fill="var(--text-subtle)" font-size="10.5">${formatHistoryTime(ts)}</text>`;
    }).join('');

    const lines = visibleSeries.map(def => {
      const segments = [];
      let coords = [];
      validPoints.forEach(p => {
        const val = historyValue(p, def.key);
        if (!Number.isFinite(val)) {
          if (coords.length) segments.push(coords);
          coords = [];
          return;
        }
        coords.push([xFor(p.timestamp), yFor(val)]);
      });
      if (coords.length) segments.push(coords);

      const dashAttr = def.dashed ? ' stroke-dasharray="4 3"' : '';
      return segments.map(seg => {
        if (seg.length === 1) {
          return `<circle cx="${seg[0][0].toFixed(1)}" cy="${seg[0][1].toFixed(1)}" r="3" fill="${def.color}"></circle>`;
        }
        const ptsStr = seg.map(c => `${c[0].toFixed(1)},${c[1].toFixed(1)}`).join(' ');
        // Subtle area fill when single series is shown in panel
        const areaHtml = (visibleSeries.length === 1 && !def.dashed)
          ? `<polygon points="${seg[0][0].toFixed(1)},${(top + plotH).toFixed(1)} ${ptsStr} ${seg[seg.length - 1][0].toFixed(1)},${(top + plotH).toFixed(1)}" fill="${def.color}" fill-opacity="0.10"></polygon>`
          : '';
        return `${areaHtml}<polyline points="${ptsStr}" fill="none" stroke="${def.color}" stroke-width="${def.dashed ? '1.7' : '2.1'}" stroke-linecap="round" stroke-linejoin="round"${dashAttr}></polyline>`;
      }).join('');
    }).join('');

    const legend = panel.series.map(def => {
      const muted = historyHiddenSeries.has(def.key);
      const latestVal = historyValue(latest, def.key);
      const valStr = Number.isFinite(latestVal) ? `${latestVal.toFixed(panel.decimals)}${def.unit}` : 'N/A';
      const keyJs = _histEscJsAttr(def.key);
      return `<span class="history-legend-item${muted ? ' muted-series' : ''}" onclick="toggleHistorySeries('${keyJs}')" title="点击切换显示 / 隐藏">
        <span class="history-dot" style="background:${def.color}"></span>${escapeHtml(def.label)}: ${valStr}
      </span>`;
    }).join('');

    // Odd trailing panel spans full width for balanced grid
    const spanFull = (panels.length % 2 === 1 && pIdx === panels.length - 1);
    return `
      <div class="history-panel-card${panel.compact ? ' compact-svg' : ''}${spanFull ? ' span-full' : ''}">
        <div class="history-panel-head">
          <div class="history-panel-title">${escapeHtml(panel.title)}</div>
          <span class="history-panel-unit">单位: ${escapeHtml(panel.unit)}</span>
        </div>
        <div class="history-panel-svg-wrap" id="history-wrap-${panel.id}">
          <svg id="history-svg-${panel.id}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(panel.title)}">
            ${ySteps}
            ${refHtml}
            ${xLabels}
            ${lines}
            <g class="history-hover" id="history-hover-group-${panel.id}">
              <line id="history-hover-line-${panel.id}" x1="${left}" y1="${top}" x2="${left}" y2="${height - bottom}" stroke="var(--text-subtle)" stroke-width="1.2" stroke-dasharray="4 3"></line>
              <g id="history-hover-dots-${panel.id}"></g>
            </g>
            <rect x="${left}" y="${top}" width="${plotW}" height="${plotH}" fill="transparent" style="cursor:crosshair" id="history-hit-${panel.id}"></rect>
          </svg>
          <div class="history-tooltip" id="history-tooltip-${panel.id}"></div>
        </div>
        <div class="history-legend">${legend}</div>
      </div>
    `;
  }).join('');

  // Render GPU User Occupancy Swimlanes (Gantt) if sessions exist
  let ganttHtml = '';
  const swimlaneIndices = historyGpuFilter === 'all' ? allIndices : [String(historyGpuFilter)];
  const ganttSessions = sessions.filter(s => swimlaneIndices.includes(String(s.gpu_index)));
  if (ganttSessions.length > 0 && swimlaneIndices.length > 0) {
    const laneH = 24, gTop = 10, gBottom = 22, gLeft = 58, gRight = 14, gWidth = 920;
    const gPlotW = gWidth - gLeft - gRight;
    const gxFor = ts => gLeft + Math.max(0, Math.min(1, (Number(ts) - minT) / span)) * gPlotW;
    const gHeight = gTop + swimlaneIndices.length * laneH + gBottom;

    const lanesSvg = swimlaneIndices.map((idx, li) => {
      const y = gTop + li * laneH;
      const laneBars = ganttSessions
        .filter(s => String(s.gpu_index) === idx)
        .map(s => {
          const x1 = gxFor(Math.max(minT, s.first_seen));
          const x2 = Math.max(x1 + 3.5, gxFor(Math.min(maxT, Math.max(s.first_seen, s.last_seen))));
          const col = historyUserColor(s.user);
          const dur = _historyDurationStr(Math.max(1, s.last_seen - s.first_seen));
          const peakGb = s.peak_mem_mb >= 1024 ? `${(s.peak_mem_mb / 1024).toFixed(1)}GB` : `${Math.round(s.peak_mem_mb || 0)}MB`;
          const tip = `${s.user} · GPU ${idx} · PID ${s.pid}\n时间: ${formatHistoryTime(s.first_seen)} ~ ${formatHistoryTime(s.last_seen)} (${dur})\n峰值显存: ${peakGb}\n命令: ${s.command || ''}`;
          const showText = (x2 - x1) >= 46;
          return `<g data-tip="${escapeHtml(tip)}" style="cursor:pointer">
            <rect x="${x1.toFixed(1)}" y="${(y + 3).toFixed(1)}" width="${(x2 - x1).toFixed(1)}" height="${laneH - 6}" rx="4" fill="${col}" fill-opacity="0.82"></rect>
            ${showText ? `<text x="${(x1 + 5).toFixed(1)}" y="${(y + 15).toFixed(1)}" fill="#fff" font-size="10" font-weight="700">${escapeHtml(String(s.user).slice(0, 10))}</text>` : ''}
          </g>`;
        }).join('');

      return `
        <line x1="${gLeft}" y1="${y + laneH}" x2="${gWidth - gRight}" y2="${y + laneH}" stroke="var(--border)" stroke-width="0.8"></line>
        <text x="${gLeft - 8}" y="${y + 15}" text-anchor="end" fill="var(--text-muted)" font-size="11" font-weight="600">GPU ${idx}</text>
        ${laneBars}
      `;
    }).join('');

    const gxLabels = [minT, minT + span / 2, maxT].map((ts, i) => {
      const x = i === 0 ? gLeft : i === 2 ? gWidth - gRight : gxFor(ts);
      const anchor = i === 0 ? 'start' : i === 2 ? 'end' : 'middle';
      return `<text x="${x.toFixed(1)}" y="${gHeight - 5}" text-anchor="${anchor}" fill="var(--text-subtle)" font-size="10.5">${formatHistoryTime(ts)}</text>`;
    }).join('');

    const userChips = userHours.map(uh => {
      const pct = totalGpuHours > 0 ? Math.round((uh.hours / totalGpuHours) * 100) : 0;
      const uJs = _histEscJsAttr(uh.user);
      const isSelected = historyProcQuery.trim().toLowerCase() === uh.user.toLowerCase();
      return `<span class="history-user-chip${isSelected ? ' active' : ''}" onclick="setHistoryProcQuery('${isSelected ? '' : uJs}', true)" title="点击按该用户筛选下方历史进程表">
        <span class="history-dot" style="background:${historyUserColor(uh.user)}"></span>
        ${escapeHtml(uh.user)} · ${uh.hours.toFixed(1)} 卡时 (${pct}%)
      </span>`;
    }).join('');

    ganttHtml = `
      <div class="history-section-card">
        <div class="history-panel-head">
          <div class="history-panel-title">&#128101; GPU 占用人时间轴与卡时分布</div>
          <span class="history-panel-unit">悬停色块可查看起止时间、峰值显存与完整启动命令</span>
        </div>
        <div class="history-user-chips">${userChips}</div>
        <div style="margin-top:10px;width:100%;overflow-x:auto">
          <svg viewBox="0 0 ${gWidth} ${gHeight}" style="width:100%;height:${Math.max(76, gHeight)}px;display:block">
            ${lanesSvg}
            ${gxLabels}
          </svg>
        </div>
      </div>
    `;
  }

  // Render Historical Process & User Table
  const {rowsHtml, matchedCount} = _buildHistoryProcRows(sessions, maxT);
  const procSectionHtml = `
    <div class="history-section-card">
      <div class="history-toolbar-row">
        <div>
          <div class="history-panel-title">&#128203; 历史运行程序与占用记录</div>
          <div style="font-size:11px;color:var(--text-subtle);margin-top:2px" id="history-proc-count">共 ${matchedCount} 条进程记录</div>
        </div>
        <div style="display:flex;gap:6px;align-items:center">
          <input class="f-input" style="width:240px;padding:5px 10px;font-size:12px" value="${escapeHtml(historyProcQuery)}" placeholder="筛选用户名 / 程序名 / 参数 / PID…" oninput="setHistoryProcQuery(this.value, false)">
          ${historyProcQuery ? `<button type="button" class="btn-tiny" onclick="setHistoryProcQuery('', true)">清除</button>` : ''}
        </div>
      </div>
      <div class="history-proc-table-wrap">
        <table class="history-proc-table">
          <thead>
            <tr>
              <th>活跃时间段 / 时长</th>
              <th>显卡</th>
              <th>占用人 / PID</th>
              <th>峰值显存</th>
              <th>启动命令 (悬停查看完整参数)</th>
            </tr>
          </thead>
          <tbody id="history-proc-tbody">${rowsHtml}</tbody>
        </table>
      </div>
    </div>
  `;

  chart.innerHTML = `
    ${gpuFilterHtml}
    ${kpiHtml}
    ${panels.length ? `
      <div class="history-inspector" id="history-inspector-bar">
        <span>&#128269; 将鼠标移入或手指滑动下方任意图表，可跨面板同步对齐时间线并查看该时刻的占用人与程序</span>
        <span>坐标系已按物理量纲独立拆分</span>
      </div>
      <div class="history-panels-grid">${panelsHtml}</div>
    ` : ''}
    ${ganttHtml}
    ${procSectionHtml}
  `;

  _historyInteractiveState = {
    points: validPoints,
    panels: interactivePanels,
    width,
    left,
    right,
    xFor,
  };

  interactivePanels.forEach(pInfo => {
    const hit = document.getElementById(`history-hit-${pInfo.id}`);
    if (hit) {
      hit.onmousemove = ev => updateHistoryHover(ev, pInfo.id);
      hit.onmouseleave = hideHistoryHover;
      hit.ontouchstart = ev => updateHistoryHover(ev, pInfo.id);
      hit.ontouchmove = ev => updateHistoryHover(ev, pInfo.id);
    }
  });
}
