// ── Cluster-Wide Analytics Report & Alert/Status Event Timeline ──────────────

function _clusterEscJsAttr(value) {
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

var clusterRange = '24h';
var clusterRequest = null;
var clusterDataCache = null;
var clusterHostSort = 'util_desc';
var clusterHiddenSeries = new Set();
var _clusterInteractiveState = null;

var eventsRange = '7d';
var eventsTypeFilter = '';
var eventsHostFilter = '';
var eventsRequest = null;
var eventsDataCache = null;
var _eventsPollInFlight = false;
var eventsLastSeenTs = (function() {
  try {
    return Number((typeof localStorage !== 'undefined' && localStorage.getItem('gnvitop-events-seen')) || 0) || 0;
  } catch (e) {
    return 0;
  }
})();

function _clusterUserColor(user) {
  if (typeof historyUserColor === 'function') return historyUserColor(user);
  const str = String(user || 'unknown');
  let hash = 0;
  for (let i = 0; i < str.length; i++) hash = ((hash << 5) - hash + str.charCodeAt(i)) | 0;
  return `hsl(${((hash % 360) + 360) % 360}, 72%, 58%)`;
}

function _formatClusterAxisTime(ts, rangeKey) {
  const d = new Date(Number(ts) * 1000);
  if (rangeKey === '7d' || rangeKey === '3d' || rangeKey === '24h') {
    return d.toLocaleString([], {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'});
  }
  return d.toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
}

function _formatClusterFullTime(ts) {
  return new Date(Number(ts) * 1000).toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function _extractClusterPointerCoords(event) {
  if (!event) return null;
  const src = (event.touches && event.touches[0]) || (event.changedTouches && event.changedTouches[0]) || event;
  const cx = Number(src.clientX);
  const cy = Number(src.clientY);
  if (!Number.isFinite(cx) || !Number.isFinite(cy)) return null;
  return {clientX: cx, clientY: cy};
}

// ── 1. Cluster-Wide Analytics Report ─────────────────────────────────────────
function openClusterReport() {
  const overlay = document.getElementById('cluster-overlay');
  if (overlay && overlay.classList) overlay.classList.add('open');
  setClusterRange(clusterRange);
}

function closeClusterReport() {
  if (clusterRequest) clusterRequest.abort();
  clusterRequest = null;
  _clusterInteractiveState = null;
  const overlay = document.getElementById('cluster-overlay');
  if (overlay && overlay.classList) overlay.classList.remove('open');
}

function setClusterRange(range) {
  clusterRange = ['1h', '6h', '24h', '3d', '7d'].includes(range) ? range : '24h';
  if (document.querySelectorAll) {
    document.querySelectorAll('.cluster-range').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.range === clusterRange);
    });
  }
  loadClusterReport();
}

function setClusterHostSort(sortKey) {
  clusterHostSort = sortKey || 'util_desc';
  if (clusterDataCache) renderClusterReport(clusterDataCache);
}

function toggleClusterSeries(key) {
  if (clusterHiddenSeries.has(key)) clusterHiddenSeries.delete(key);
  else clusterHiddenSeries.add(key);
  if (clusterDataCache) renderClusterReport(clusterDataCache);
}

async function loadClusterReport() {
  if (clusterRequest) clusterRequest.abort();
  const controller = new AbortController();
  clusterRequest = controller;
  const range = clusterRange;
  const chart = document.getElementById('cluster-chart');
  if (chart && !clusterDataCache) {
    chart.innerHTML = '<div class="history-empty">正在加载全集群汇总数据…</div>';
  }
  try {
    const resp = await fetch(`/api/history/cluster?range=${encodeURIComponent(range)}`, {signal: controller.signal});
    const data = await resp.json();
    if (clusterRequest !== controller) return;
    if (!resp.ok) throw new Error(data.error || '集群汇总请求失败');
    clusterDataCache = data;
    renderClusterReport(data);
  } catch (e) {
    if (e.name === 'AbortError' || clusterRequest !== controller) return;
    if (chart) chart.innerHTML = `<div class="history-empty">加载集群报表失败：${escapeHtml(e.message)}</div>`;
  } finally {
    if (clusterRequest === controller) clusterRequest = null;
  }
}

function _clusterBucketVal(bucket, key) {
  if (!bucket) return NaN;
  const raw = bucket[key];
  if (raw === null || raw === undefined || raw === '') return NaN;
  const n = Number(raw);
  return Number.isFinite(n) ? n : NaN;
}

function _buildClusterPanels(buckets, kpi) {
  const panels = [];
  const hasAny = key => (buckets || []).some(b => Number.isFinite(_clusterBucketVal(b, key)));

  if (hasAny('cluster_util_pct')) {
    panels.push({
      id: 'c_util',
      title: '全集群加权 GPU 算力利用率',
      unit: '%',
      yMin: 0,
      yMax: 100,
      decimals: 1,
      series: [{key: 'cluster_util_pct', label: '集群平均利用率', shortLabel: '集群算力', color: '#38bdf8', unit: '%'}],
    });
  }

  if (hasAny('total_mem_used_gb')) {
    let maxGb = Number((kpi && kpi.max_mem_total_gb) || 0);
    (buckets || []).forEach(b => {
      const u = _clusterBucketVal(b, 'total_mem_used_gb');
      const t = _clusterBucketVal(b, 'total_mem_total_gb');
      if (Number.isFinite(u)) maxGb = Math.max(maxGb, u);
      if (Number.isFinite(t)) maxGb = Math.max(maxGb, t);
    });
    const niceMaxGb = maxGb > 0 ? Math.max(16, Math.ceil(maxGb / 16) * 16) : 64;
    const capGb = Number((kpi && kpi.max_mem_total_gb) || 0);
    panels.push({
      id: 'c_mem',
      title: '全集群已用总显存',
      unit: 'GB',
      yMin: 0,
      yMax: niceMaxGb,
      decimals: 1,
      refLine: capGb > 0 ? {value: capGb, label: `总显存容量 ${capGb.toFixed(0)}GB`, color: 'rgba(167, 139, 250, 0.45)'} : null,
      series: [{key: 'total_mem_used_gb', label: '已用总显存', shortLabel: '已用显存', color: '#a78bfa', unit: ' GB'}],
    });
  }

  if (hasAny('total_power_w')) {
    let maxW = 200;
    (buckets || []).forEach(b => {
      const pw = _clusterBucketVal(b, 'total_power_w');
      if (Number.isFinite(pw)) maxW = Math.max(maxW, pw);
    });
    const niceMaxW = Math.max(200, Math.ceil(maxW / 100) * 100);
    panels.push({
      id: 'c_power',
      title: '全集群显卡总实时功耗',
      unit: 'W',
      yMin: 0,
      yMax: niceMaxW,
      decimals: 0,
      series: [{key: 'total_power_w', label: '集群总功耗', shortLabel: '总功耗', color: '#f59e0b', unit: ' W'}],
    });
  }

  if (hasAny('online_gpus')) {
    let maxG = 4;
    (buckets || []).forEach(b => {
      const g = _clusterBucketVal(b, 'online_gpus');
      if (Number.isFinite(g)) maxG = Math.max(maxG, g);
    });
    const niceMaxG = Math.max(4, Math.ceil(maxG / 4) * 4);
    panels.push({
      id: 'c_gpus',
      title: '在线可用加速器总卡数',
      unit: '张',
      yMin: 0,
      yMax: niceMaxG,
      decimals: 0,
      compact: true,
      series: [{key: 'online_gpus', label: '在线 GPU 总数', shortLabel: '在线卡数', color: '#22c55e', unit: ' 张'}],
    });
  }

  return panels;
}

function updateClusterHover(event, panelId) {
  const st = _clusterInteractiveState;
  if (!st || !st.buckets.length) return;
  const coords = _extractClusterPointerCoords(event);
  if (!coords) return;
  const svg = document.getElementById(`cluster-svg-${panelId}`);
  if (!svg || !svg.getScreenCTM) return;
  const matrix = svg.getScreenCTM();
  if (!matrix) return;
  const pt = svg.createSVGPoint();
  pt.x = coords.clientX;
  pt.y = coords.clientY;
  const svgPt = pt.matrixTransform(matrix.inverse());
  const svgX = Math.max(st.left, Math.min(st.width - st.right, svgPt.x));

  let best = st.buckets[0];
  let bestDist = Infinity;
  st.buckets.forEach(b => {
    const dist = Math.abs(st.xFor(b.timestamp) - svgX);
    if (dist < bestDist) {
      best = b;
      bestDist = dist;
    }
  });

  const x = st.xFor(best.timestamp);
  st.panels.forEach(pInfo => {
    const g = document.getElementById(`cluster-hover-group-${pInfo.id}`);
    const ln = document.getElementById(`cluster-hover-line-${pInfo.id}`);
    const dots = document.getElementById(`cluster-hover-dots-${pInfo.id}`);
    if (g) g.style.opacity = '1';
    if (ln) {
      ln.setAttribute('x1', x.toFixed(1));
      ln.setAttribute('x2', x.toFixed(1));
    }
    if (dots) {
      dots.innerHTML = pInfo.visibleSeries.map(def => {
        const val = _clusterBucketVal(best, def.key);
        if (!Number.isFinite(val)) return '';
        return `<circle cx="${x.toFixed(1)}" cy="${pInfo.yFor(val).toFixed(1)}" r="4" fill="${def.color}" stroke="var(--surface)" stroke-width="1.8"></circle>`;
      }).join('');
    }
    const tip = document.getElementById(`cluster-tooltip-${pInfo.id}`);
    if (tip && pInfo.id !== panelId) tip.style.display = 'none';
  });

  const activePanel = st.panels.find(p => p.id === panelId);
  const tooltip = document.getElementById(`cluster-tooltip-${panelId}`);
  const wrap = document.getElementById(`cluster-wrap-${panelId}`);
  if (activePanel && tooltip && wrap) {
    const rows = activePanel.visibleSeries.map(def => {
      const val = _clusterBucketVal(best, def.key);
      if (!Number.isFinite(val)) return '';
      return `<div class="history-tooltip-row">
        <span class="history-tooltip-label"><span class="history-dot" style="background:${def.color}"></span>${escapeHtml(def.shortLabel || def.label)}</span>
        <strong>${val.toFixed(activePanel.decimals)}${def.unit}</strong>
      </div>`;
    }).join('');
    const hostLine = `<div style="margin-top:5px;padding-top:5px;border-top:1px solid var(--border);font-size:11px;color:var(--text-subtle)">在线主机 ${best.online_hosts ?? 0}/${best.total_hosts ?? 0} 台 · ${best.online_gpus ?? 0} 张卡</div>`;
    tooltip.innerHTML = `<div class="history-tooltip-title">${_formatClusterFullTime(best.timestamp)}</div>${rows}${hostLine}`;
    tooltip.style.display = 'block';

    const rect = wrap.getBoundingClientRect();
    const tw = tooltip.offsetWidth || 185;
    const th = tooltip.offsetHeight || 90;
    let lx = coords.clientX - rect.left + 14;
    let ty = coords.clientY - rect.top + 10;
    if (lx + tw > rect.width - 6) lx = coords.clientX - rect.left - tw - 14;
    if (ty + th > rect.height - 6) ty = Math.max(4, rect.height - th - 6);
    tooltip.style.left = Math.max(6, lx) + 'px';
    tooltip.style.top = Math.max(4, ty) + 'px';
  }

  const inspector = document.getElementById('cluster-inspector-bar');
  if (inspector) {
    const parts = [];
    if (best.cluster_util_pct != null) parts.push(`算力 ${best.cluster_util_pct.toFixed(1)}%`);
    if (best.total_mem_used_gb != null) parts.push(`已用显存 ${best.total_mem_used_gb.toFixed(1)} GB`);
    if (best.total_power_w != null) parts.push(`总功耗 ${Math.round(best.total_power_w)} W`);
    inspector.innerHTML = `
      <span><strong style="color:var(--text-strong)">&#128338; ${_formatClusterFullTime(best.timestamp)}</strong> · 在线 ${best.online_hosts ?? 0} 台 / ${best.online_gpus ?? 0} 张卡</span>
      <span style="color:var(--local-text);font-weight:600">${escapeHtml(parts.join(' · ') || '该时刻暂无数值采样')}</span>
    `;
  }
}

function hideClusterHover() {
  const st = _clusterInteractiveState;
  if (!st) return;
  st.panels.forEach(pInfo => {
    const g = document.getElementById(`cluster-hover-group-${pInfo.id}`);
    const tip = document.getElementById(`cluster-tooltip-${pInfo.id}`);
    if (g) g.style.opacity = '0';
    if (tip) tip.style.display = 'none';
  });
}

function _sortClusterHosts(hosts, sortKey) {
  const arr = [...(hosts || [])];
  if (sortKey === 'util_asc') {
    // Highlight idle online machines first, placing offline/unknown at bottom
    arr.sort((a, b) => {
      const aNull = a.avg_util_pct == null ? 1 : 0;
      const bNull = b.avg_util_pct == null ? 1 : 0;
      if (aNull !== bNull) return aNull - bNull;
      return (a.avg_util_pct || 0) - (b.avg_util_pct || 0) || String(a.alias).localeCompare(String(b.alias));
    });
  } else if (sortKey === 'hours_desc') {
    arr.sort((a, b) => (b.occupied_gpu_hours || 0) - (a.occupied_gpu_hours || 0) || (b.avg_util_pct || 0) - (a.avg_util_pct || 0));
  } else if (sortKey === 'power_desc') {
    arr.sort((a, b) => (b.avg_power_w || -1) - (a.avg_power_w || -1) || (b.avg_util_pct || 0) - (a.avg_util_pct || 0));
  } else {
    arr.sort((a, b) => {
      const aNull = a.avg_util_pct == null ? 1 : 0;
      const bNull = b.avg_util_pct == null ? 1 : 0;
      if (aNull !== bNull) return aNull - bNull;
      return (b.avg_util_pct || 0) - (a.avg_util_pct || 0) || String(a.alias).localeCompare(String(b.alias));
    });
  }
  return arr;
}

function renderClusterReport(data) {
  const chart = document.getElementById('cluster-chart');
  if (!chart) return;
  clusterDataCache = data;

  const buckets = (data && data.buckets) || [];
  const hosts = (data && data.hosts) || [];
  const users = (data && data.users) || [];
  const kpi = (data && data.kpi) || {};
  const rangeKey = (data && data.range) || clusterRange;

  if (!buckets.length && !hosts.length && !users.length) {
    chart.innerHTML = '<div class="history-empty">暂无全集群历史采样记录，后台完成首次刷新采集后即可查看汇总走势与卡时排行。</div>';
    return;
  }

  const bucketMins = data && data.bucket_seconds
    ? (data.bucket_seconds >= 60 ? `${Math.round(data.bucket_seconds / 60)} 分钟` : `${data.bucket_seconds} 秒`)
    : '';
  const subtitle = document.getElementById('cluster-subtitle');
  if (subtitle) {
    subtitle.textContent = `涵盖 ${kpi.host_count || hosts.length} 台主机 · 聚合粒度 ${bucketMins || '自动'}（${buckets.length} 个时间桶） · 保留 7 天`;
  }

  const kwhText = kpi.estimated_kwh != null ? `区间累计约 ${Number(kpi.estimated_kwh).toFixed(2)} kWh (度电)` : '设备未上报功耗传感器';
  const memCapSub = kpi.max_mem_total_gb != null ? `集群总显存池 ${Number(kpi.max_mem_total_gb).toFixed(0)} GB` : '显存水位汇总';

  const kpiHtml = `
    <div class="history-kpi-grid">
      <div class="history-kpi-card">
        <div class="history-kpi-label">全集群平均 / 峰值算力利用率</div>
        <div class="history-kpi-val">${kpi.avg_util_pct != null ? `${Number(kpi.avg_util_pct).toFixed(1)}%` : 'N/A'} <span style="font-size:13px;font-weight:600;color:var(--text-muted)">/ ${kpi.peak_util_pct != null ? `${Number(kpi.peak_util_pct).toFixed(0)}%` : 'N/A'}</span></div>
        <div class="history-kpi-sub">按各机在线 GPU 卡数加权</div>
      </div>
      <div class="history-kpi-card">
        <div class="history-kpi-label">活跃主机 · 峰值在线 GPU</div>
        <div class="history-kpi-val">${kpi.host_count ?? hosts.length} 台 <span style="font-size:13px;font-weight:600;color:var(--success-text)">· ${kpi.max_online_gpus ?? 0} 张卡</span></div>
        <div class="history-kpi-sub">跨全部网段统一汇总</div>
      </div>
      <div class="history-kpi-card">
        <div class="history-kpi-label">全集群峰值已用显存</div>
        <div class="history-kpi-val">${kpi.peak_mem_used_gb != null ? `${Number(kpi.peak_mem_used_gb).toFixed(1)} GB` : 'N/A'}</div>
        <div class="history-kpi-sub">${escapeHtml(memCapSub)}</div>
      </div>
      <div class="history-kpi-card">
        <div class="history-kpi-label">显卡总功耗 (均值 / 峰值)</div>
        <div class="history-kpi-val">${kpi.avg_power_w != null ? `${Math.round(kpi.avg_power_w)}W` : 'N/A'}${kpi.peak_power_w != null ? ` <span style="font-size:13px;font-weight:600;color:var(--warning-text)">/ ${Math.round(kpi.peak_power_w)}W</span>` : ''}</div>
        <div class="history-kpi-sub">${escapeHtml(kwhText)}</div>
      </div>
      <div class="history-kpi-card">
        <div class="history-kpi-label">活跃用户 · 累计总卡时</div>
        <div class="history-kpi-val">${kpi.active_users_count ?? users.length} 人 <span style="font-size:13px;font-weight:600;color:var(--local-text)">· ${Number(kpi.total_gpu_hours || 0).toFixed(1)} 卡时</span></div>
        <div class="history-kpi-sub">多进程自动去重 · 共 ${kpi.total_sessions_count ?? 0} 条进程</div>
      </div>
    </div>
  `;

  // Render synchronized multi-panel cluster trend charts
  const panels = _buildClusterPanels(buckets, kpi);
  let chartsHtml = '';
  const interactivePanels = [];
  const width = 560, left = 46, right = 14, top = 16, bottom = 26;
  const plotW = width - left - right;
  let minT = Number(data.cutoff || 0);
  let maxT = Number(data.now || 0);
  if (buckets.length >= 2) {
    minT = Number(buckets[0].timestamp);
    maxT = Number(buckets[buckets.length - 1].timestamp);
  } else if (buckets.length === 1) {
    maxT = Math.max(maxT, Number(buckets[0].timestamp));
    minT = Math.min(minT || (maxT - 3600), Number(buckets[0].timestamp) - 60);
  }
  const span = Math.max(maxT - minT, 1);
  const xFor = ts => left + ((Number(ts) - minT) / span) * plotW;

  if (panels.length > 0 && buckets.length > 0) {
    const xTicks = [minT, minT + span * 0.5, maxT];
    const latestBucket = buckets[buckets.length - 1] || {};

    const panelsCards = panels.map((panel, pIdx) => {
      const height = panel.compact ? 160 : 185;
      const plotH = height - top - bottom;
      const ySpan = Math.max(panel.yMax - panel.yMin, 1);
      const yFor = val => top + (1 - Math.max(0, Math.min(ySpan, Number(val) - panel.yMin)) / ySpan) * plotH;

      const visibleSeries = panel.series.filter(d => !clusterHiddenSeries.has(d.key));
      interactivePanels.push({id: panel.id, yFor, decimals: panel.decimals, visibleSeries});

      const ySteps = [0, 0.25, 0.5, 0.75, 1].map(r => {
        const v = panel.yMin + r * ySpan;
        const y = yFor(v);
        const lbl = Number.isInteger(v) ? String(v) : v.toFixed(1);
        return `<line x1="${left}" y1="${y.toFixed(1)}" x2="${width - right}" y2="${y.toFixed(1)}" stroke="var(--border)" stroke-width="1"></line>
          <text x="${left - 7}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" fill="var(--text-subtle)" font-size="10.5">${lbl}</text>`;
      }).join('');

      const refHtml = (panel.refLine && panel.refLine.value > panel.yMin && panel.refLine.value <= panel.yMax)
        ? `<line x1="${left}" y1="${yFor(panel.refLine.value).toFixed(1)}" x2="${width - right}" y2="${yFor(panel.refLine.value).toFixed(1)}" stroke="${panel.refLine.color}" stroke-width="1.2" stroke-dasharray="4 3"></line>
           <text x="${width - right - 4}" y="${(yFor(panel.refLine.value) - 4).toFixed(1)}" text-anchor="end" fill="${panel.refLine.color}" font-size="9.5">${escapeHtml(panel.refLine.label)}</text>`
        : '';

      const xLabels = xTicks.map((ts, i) => {
        const x = i === 0 ? left : i === 2 ? width - right : xFor(ts);
        const anchor = i === 0 ? 'start' : i === 2 ? 'end' : 'middle';
        return `<text x="${x.toFixed(1)}" y="${height - 7}" text-anchor="${anchor}" fill="var(--text-subtle)" font-size="10.5">${_formatClusterAxisTime(ts, rangeKey)}</text>`;
      }).join('');

      const lines = visibleSeries.map(def => {
        const segments = [];
        let coords = [];
        buckets.forEach(b => {
          const val = _clusterBucketVal(b, def.key);
          if (!Number.isFinite(val)) {
            if (coords.length) segments.push(coords);
            coords = [];
            return;
          }
          coords.push([xFor(b.timestamp), yFor(val)]);
        });
        if (coords.length) segments.push(coords);
        return segments.map(seg => {
          if (seg.length === 1) {
            return `<circle cx="${seg[0][0].toFixed(1)}" cy="${seg[0][1].toFixed(1)}" r="3.2" fill="${def.color}"></circle>`;
          }
          const ptsStr = seg.map(c => `${c[0].toFixed(1)},${c[1].toFixed(1)}`).join(' ');
          const area = `<polygon points="${seg[0][0].toFixed(1)},${(top + plotH).toFixed(1)} ${ptsStr} ${seg[seg.length - 1][0].toFixed(1)},${(top + plotH).toFixed(1)}" fill="${def.color}" fill-opacity="0.11"></polygon>`;
          return `${area}<polyline points="${ptsStr}" fill="none" stroke="${def.color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"></polyline>`;
        }).join('');
      }).join('');

      const legend = panel.series.map(def => {
        const muted = clusterHiddenSeries.has(def.key);
        const latestVal = _clusterBucketVal(latestBucket, def.key);
        const valStr = Number.isFinite(latestVal) ? `${latestVal.toFixed(panel.decimals)}${def.unit}` : 'N/A';
        const keyJs = _clusterEscJsAttr(def.key);
        return `<span class="history-legend-item${muted ? ' muted-series' : ''}" onclick="toggleClusterSeries('${keyJs}')">
          <span class="history-dot" style="background:${def.color}"></span>${escapeHtml(def.label)}: ${valStr}
        </span>`;
      }).join('');

      const spanFull = (panels.length % 2 === 1 && pIdx === panels.length - 1);
      return `
        <div class="history-panel-card${panel.compact ? ' compact-svg' : ''}${spanFull ? ' span-full' : ''}">
          <div class="history-panel-head">
            <div class="history-panel-title">${escapeHtml(panel.title)}</div>
            <span class="history-panel-unit">单位: ${escapeHtml(panel.unit)}</span>
          </div>
          <div class="history-panel-svg-wrap" id="cluster-wrap-${panel.id}">
            <svg id="cluster-svg-${panel.id}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(panel.title)}">
              ${ySteps}
              ${refHtml}
              ${xLabels}
              ${lines}
              <g class="history-hover" id="cluster-hover-group-${panel.id}">
                <line id="cluster-hover-line-${panel.id}" x1="${left}" y1="${top}" x2="${left}" y2="${height - bottom}" stroke="var(--text-subtle)" stroke-width="1.2" stroke-dasharray="4 3"></line>
                <g id="cluster-hover-dots-${panel.id}"></g>
              </g>
              <rect x="${left}" y="${top}" width="${plotW}" height="${plotH}" fill="transparent" style="cursor:crosshair" id="cluster-hit-${panel.id}"></rect>
            </svg>
            <div class="history-tooltip" id="cluster-tooltip-${panel.id}"></div>
          </div>
          <div class="history-legend">${legend}</div>
        </div>
      `;
    }).join('');

    chartsHtml = `
      <div class="history-inspector" id="cluster-inspector-bar">
        <span>&#128269; 鼠标悬停或手指横向滑动任意趋势图，可同步查看该时刻全集群在线卡数、总显存与总功率</span>
        <span>多维时间桶自动对齐</span>
      </div>
      <div class="history-panels-grid">${panelsCards}</div>
    `;
  }

  // User GPU-Hour Leaderboard
  let leaderboardHtml = '';
  if (users.length > 0) {
    const maxUserHours = Math.max(...users.map(u => Number(u.gpu_hours) || 0), 0.01);
    const rows = users.map((u, idx) => {
      const rank = idx + 1;
      const col = _clusterUserColor(u.user);
      const barPct = Math.max(2, Math.min(100, ((Number(u.gpu_hours) || 0) / maxUserHours) * 100));
      const peakMemText = u.peak_mem_mb >= 1024 ? `${(u.peak_mem_mb / 1024).toFixed(1)} GB` : `${Math.round(u.peak_mem_mb || 0)} MB`;
      const rankBadgeStyle = rank === 1
        ? 'background:rgba(250,204,21,0.18);color:#facc15;border:1px solid rgba(250,204,21,0.4)'
        : rank === 2
          ? 'background:rgba(148,163,184,0.18);color:#cbd5e1;border:1px solid rgba(148,163,184,0.4)'
          : rank === 3
            ? 'background:rgba(251,146,60,0.18);color:#fb923c;border:1px solid rgba(251,146,60,0.4)'
            : 'background:var(--surface);color:var(--text-subtle);border:1px solid var(--border)';
      const hostChips = (u.top_hosts || []).map(th => {
        const aJs = _clusterEscJsAttr(th.alias || '');
        return `<button type="button" class="btn-tiny" style="padding:2px 7px;font-size:11px" onclick="closeClusterReport(); openHistory('${aJs}');" title="点击跳转查看 ${escapeHtml(th.alias)} 历史详情">
          ${escapeHtml(th.alias)} · ${Number(th.gpu_hours || 0).toFixed(1)}h
        </button>`;
      }).join('');

      return `
        <div class="cluster-leader-row">
          <div class="cluster-leader-top">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <span style="font-size:11px;font-weight:800;padding:1px 7px;border-radius:999px;${rankBadgeStyle}">#${rank}</span>
              <span style="display:inline-flex;align-items:center;gap:6px;font-weight:700;color:var(--text-strong)">
                <span class="history-dot" style="background:${col}"></span>${escapeHtml(u.user)}
              </span>
              <span style="font-size:11.5px;color:var(--text-subtle)">单进程峰值显存 ${peakMemText} · ${u.session_count || 0} 个进程会话</span>
            </div>
            <div style="font-weight:800;color:var(--text-strong)">
              ${Number(u.gpu_hours || 0).toFixed(2)} 卡时
              <span style="font-size:11.5px;font-weight:600;color:var(--local-text);margin-left:4px">(${Number(u.share_pct || 0).toFixed(1)}%)</span>
            </div>
          </div>
          <div class="cluster-bar-track">
            <div class="cluster-bar-fill" style="width:${barPct.toFixed(1)}%;background:${col}"></div>
          </div>
          ${hostChips ? `<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:2px"><span style="font-size:11px;color:var(--text-subtle)">主力分布：</span>${hostChips}</div>` : ''}
        </div>
      `;
    }).join('');

    leaderboardHtml = `
      <div class="history-section-card">
        <div class="history-panel-head">
          <div class="history-panel-title">&#127942; 跨集群用户总卡时排行榜</div>
          <span class="history-panel-unit">同一用户在同一张卡上的多进程 Worker 已按时间轴合并去重</span>
        </div>
        <div class="cluster-leader-list">${rows}</div>
      </div>
    `;
  } else {
    leaderboardHtml = `
      <div class="history-section-card">
        <div class="history-panel-title">&#127942; 跨集群用户总卡时排行榜</div>
        <div style="color:var(--text-subtle);font-size:12.5px;padding:14px 0 4px">所选时间范围内暂无用户 GPU 进程归档记录。</div>
      </div>
    `;
  }

  // Per-Host Utilization & Idle Matrix Table
  const sortedHosts = _sortClusterHosts(hosts, clusterHostSort);
  const hostRowsHtml = sortedHosts.map(h => {
    const aJs = _clusterEscJsAttr(h.alias || '');
    const avgU = h.avg_util_pct;
    const isIdle = avgU != null && avgU < 10;
    const isBusy = avgU != null && avgU >= 75;
    const stateTag = isIdle
      ? '<span class="meta-tag" style="background:var(--success-bg);color:var(--success-text)">闲置 &lt;10%</span>'
      : isBusy
        ? '<span class="meta-tag" style="background:var(--error-bg);color:var(--error-text)">高负载</span>'
        : '';
    const zoneTag = h.zone ? `<span class="meta-tag">${escapeHtml(h.zone)}</span>` : '';
    const ephTag = h.is_ephemeral ? '<span class="meta-tag ephemeral-ok">临时租用</span>' : '';
    const gpuSpec = h.max_gpu_count
      ? `${h.max_gpu_count}x ${escapeHtml(h.gpu_model || 'GPU')}`
      : (h.gpu_model ? escapeHtml(h.gpu_model) : '无 GPU');
    const utilBarW = avgU != null ? Math.max(0, Math.min(100, avgU)) : 0;
    const utilColor = avgU == null ? 'var(--text-subtle)' : avgU < 10 ? 'var(--success-text)' : avgU < 65 ? 'var(--local-text)' : 'var(--warning-text)';
    const memStr = h.peak_mem_used_gb != null
      ? `${h.avg_mem_used_gb != null ? h.avg_mem_used_gb.toFixed(1) : '?'} / ${h.peak_mem_used_gb.toFixed(1)} GB${h.max_mem_total_gb ? ` (共 ${h.max_mem_total_gb.toFixed(0)}G)` : ''}`
      : 'N/A';
    const pwrTempParts = [];
    if (h.avg_power_w != null) pwrTempParts.push(`${Math.round(h.avg_power_w)}W (峰 ${Math.round(h.peak_power_w || h.avg_power_w)}W)`);
    if (h.peak_temp_c != null) pwrTempParts.push(`最高 ${Math.round(h.peak_temp_c)}°C`);

    return `
      <tr>
        <td>
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
            <strong style="color:var(--text-strong);cursor:pointer" onclick="closeClusterReport(); openHistory('${aJs}');">${escapeHtml(h.alias)}</strong>
            ${zoneTag}${ephTag}${stateTag}
          </div>
          <div style="font-size:11px;color:var(--text-subtle);margin-top:2px">${gpuSpec}</div>
        </td>
        <td style="white-space:nowrap">
          <span style="color:${(h.online_pct || 0) >= 95 ? 'var(--success-text)' : (h.online_pct || 0) >= 50 ? 'var(--warning-text)' : 'var(--error-text)'};font-weight:700">${Number(h.online_pct || 0).toFixed(0)}%</span>
          <span style="font-size:11px;color:var(--text-subtle)"> (${h.ok_count || 0}/${h.sample_count || 0})</span>
        </td>
        <td style="min-width:140px">
          ${avgU != null ? `
            <div style="display:flex;align-items:center;justify-content:space-between;font-size:12px">
              <strong style="color:${utilColor}">${avgU.toFixed(1)}%</strong>
              <span style="font-size:11px;color:var(--text-subtle)">峰值 ${h.peak_util_pct != null ? h.peak_util_pct.toFixed(0) + '%' : 'N/A'}</span>
            </div>
            <div class="bar-track" style="height:5px;margin-top:4px"><div class="bar-fill" style="width:${utilBarW}%;background:${utilColor}"></div></div>
          ` : '<span style="color:var(--text-subtle)">N/A</span>'}
        </td>
        <td style="white-space:nowrap;font-size:12px">${escapeHtml(memStr)}</td>
        <td style="white-space:nowrap;font-size:12px;color:var(--text-muted)">${escapeHtml(pwrTempParts.join(' · ') || 'N/A')}</td>
        <td style="white-space:nowrap">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
            <strong style="color:var(--local-text)">${Number(h.occupied_gpu_hours || 0).toFixed(1)} 卡时</strong>
            <button type="button" class="btn-tiny" onclick="closeClusterReport(); openHistory('${aJs}');">单机详情 &rarr;</button>
          </div>
        </td>
      </tr>
    `;
  }).join('');

  const hostComparisonHtml = `
    <div class="history-section-card">
      <div class="history-toolbar-row">
        <div>
          <div class="history-panel-title">&#128421; 各主机利用率、功耗与闲置对比 (${hosts.length} 台)</div>
          <div style="font-size:11px;color:var(--text-subtle);margin-top:2px">快速定位长期空转的闲置机器或高负载热点节点，点击主机可下钻查看单机 6 维曲线</div>
        </div>
        <div class="history-gpu-pills">
          <button type="button" class="history-gpu-pill${clusterHostSort === 'util_desc' ? ' active' : ''}" onclick="setClusterHostSort('util_desc')">算力 高&rarr;低</button>
          <button type="button" class="history-gpu-pill${clusterHostSort === 'util_asc' ? ' active' : ''}" onclick="setClusterHostSort('util_asc')">优先看闲置机</button>
          <button type="button" class="history-gpu-pill${clusterHostSort === 'hours_desc' ? ' active' : ''}" onclick="setClusterHostSort('hours_desc')">按被占卡时</button>
          <button type="button" class="history-gpu-pill${clusterHostSort === 'power_desc' ? ' active' : ''}" onclick="setClusterHostSort('power_desc')">按平均功耗</button>
        </div>
      </div>
      <div class="history-proc-table-wrap" style="max-height:360px">
        <table class="history-proc-table">
          <thead>
            <tr>
              <th>主机 / 规格</th>
              <th>在线率</th>
              <th>平均 / 峰值算力利用率</th>
              <th>平均 / 峰值已用显存</th>
              <th>平均功耗 / 峰值温度</th>
              <th>累计被占卡时</th>
            </tr>
          </thead>
          <tbody>
            ${hostRowsHtml || '<tr><td colspan="6" style="text-align:center;color:var(--text-subtle);padding:20px">暂无主机采样记录</td></tr>'}
          </tbody>
        </table>
      </div>
    </div>
  `;

  chart.innerHTML = `${kpiHtml}${chartsHtml}${leaderboardHtml}${hostComparisonHtml}`;

  _clusterInteractiveState = {
    buckets,
    panels: interactivePanels,
    width,
    left,
    right,
    xFor,
  };

  interactivePanels.forEach(pInfo => {
    const hit = document.getElementById(`cluster-hit-${pInfo.id}`);
    if (hit) {
      hit.onmousemove = ev => updateClusterHover(ev, pInfo.id);
      hit.onmouseleave = hideClusterHover;
      hit.ontouchstart = ev => updateClusterHover(ev, pInfo.id);
      hit.ontouchmove = ev => updateClusterHover(ev, pInfo.id);
    }
  });
}

// ── 2. Persistent Alert & Status Event Timeline ──────────────────────────────
const _EVENT_TYPE_META = {
  host_offline:       {icon: '&#128308;', label: '主机离线', sev: 'critical'},
  host_recover:       {icon: '&#128994;', label: '恢复上线', sev: 'success'},
  gpu_hang:           {icon: '&#9888;',   label: '疑似卡死', sev: 'warning'},
  gpu_idle:           {icon: '&#10024;',  label: '显卡空闲释放', sev: 'info'},
  disk_low:           {icon: '&#128190;', label: '磁盘空间预警', sev: 'warning'},
  gpu_overheat:       {icon: '&#127777;', label: 'GPU 高温', sev: 'warning'},
  ephemeral_expiring: {icon: '&#9200;',   label: '租用即将到期', sev: 'warning'},
  agent:              {icon: '&#129302;', label: 'Agent 通知', sev: 'info'},
  cli:                {icon: '&#128187;', label: 'CLI 通知', sev: 'info'},
  manual:             {icon: '&#128227;', label: '手动通知', sev: 'info'},
  test:               {icon: '&#128640;', label: '通知测试', sev: 'info'},
};

const _EVENT_FILTER_TABS = [
  {key: '', label: '全部事件'},
  {key: 'gpu_hang', label: '⚠️ 疑似卡死'},
  {key: 'host_offline,host_recover', label: '🔴 离线 / 恢复'},
  {key: 'gpu_idle', label: '✨ 空闲释放'},
  {key: 'disk_low,gpu_overheat,ephemeral_expiring', label: '💾 空间 / 高温 / 到期'},
  {key: 'agent,cli,manual', label: '🤖 Agent / CLI'},
];

function _formatRelativeTime(ts) {
  const diff = Math.max(0, Math.floor(Date.now() / 1000 - Number(ts || 0)));
  if (diff < 60) return '刚刚';
  if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} 小时前`;
  return `${Math.floor(diff / 86400)} 天前`;
}

function markEventsSeen(latestTs) {
  const candidateTs = Number(latestTs)
    || Number((eventsDataCache && eventsDataCache.latest_ts) || 0)
    || Number((typeof lastData !== 'undefined' && lastData && lastData.updated_at) || 0)
    || (Date.now() / 1000);
  eventsLastSeenTs = Math.max(eventsLastSeenTs, candidateTs);
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem('gnvitop-events-seen', String(eventsLastSeenTs));
    }
  } catch (e) {}
  const badge = document.getElementById('events-unread-badge');
  if (badge) {
    badge.style.display = 'none';
    badge.textContent = '0';
  }
}

function updateUnreadEventsBadge(events) {
  const badge = document.getElementById('events-unread-badge');
  if (!badge) return;
  const overlay = document.getElementById('events-overlay');
  if (overlay && overlay.classList && overlay.classList.contains('open')) {
    const topTs = (events && events.length) ? Number(events[0].timestamp || 0) : 0;
    markEventsSeen(topTs);
    return;
  }
  const baseline = eventsLastSeenTs > 0 ? eventsLastSeenTs : (Date.now() / 1000 - 86400);
  const unread = (events || []).filter(ev => Number(ev.timestamp || 0) > baseline).length;
  if (unread > 0) {
    badge.textContent = unread > 99 ? '99+' : String(unread);
    badge.style.display = 'inline-flex';
  } else {
    badge.style.display = 'none';
  }
}

async function pollUnreadEventsCount() {
  if (_eventsPollInFlight || typeof fetch !== 'function') return;
  _eventsPollInFlight = true;
  try {
    const resp = await fetch('/api/events?range=7d&limit=50');
    if (!resp.ok) return;
    const data = await resp.json();
    if (data && Array.isArray(data.events)) {
      updateUnreadEventsBadge(data.events);
    }
  } catch (e) {
  } finally {
    _eventsPollInFlight = false;
  }
}

function openEventsTimeline(preselectHost = '') {
  if (preselectHost) eventsHostFilter = preselectHost;
  const overlay = document.getElementById('events-overlay');
  if (overlay && overlay.classList) overlay.classList.add('open');
  markEventsSeen();
  setEventsRange(eventsRange);
}

function closeEventsTimeline() {
  if (eventsRequest) eventsRequest.abort();
  eventsRequest = null;
  const overlay = document.getElementById('events-overlay');
  if (overlay && overlay.classList) overlay.classList.remove('open');
}

function setEventsRange(range) {
  eventsRange = ['24h', '7d', 'all'].includes(range) ? range : '7d';
  if (document.querySelectorAll) {
    document.querySelectorAll('.events-range').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.range === eventsRange);
    });
  }
  loadEventsTimeline();
}

function setEventsTypeFilter(typeStr) {
  eventsTypeFilter = String(typeStr || '');
  loadEventsTimeline();
}

function setEventsHostFilter(alias) {
  eventsHostFilter = String(alias || '');
  if (eventsDataCache) renderEventsTimeline(eventsDataCache);
}

async function clearAllEventsConfirm() {
  const targetMsg = eventsHostFilter
    ? `确定清空主机「${eventsHostFilter}」的全部历史事件记录吗？`
    : '确定清空全部集群告警与事件时间线记录吗？';
  if (typeof uiConfirm === 'function' && !(await uiConfirm(targetMsg))) return;
  try {
    const resp = await fetch('/api/events/clear', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(eventsHostFilter ? {host: eventsHostFilter} : {}),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || '清空失败');
    if (typeof showToast === 'function') {
      showToast(`已清理 ${data.deleted || 0} 条事件记录`);
    }
    loadEventsTimeline();
  } catch (e) {
    if (typeof showToast === 'function') showToast('清空失败：' + e.message);
  }
}

async function loadEventsTimeline() {
  if (eventsRequest) eventsRequest.abort();
  const controller = new AbortController();
  eventsRequest = controller;
  const bodyEl = document.getElementById('events-body');
  if (bodyEl && !eventsDataCache) {
    bodyEl.innerHTML = '<div class="history-empty">正在加载事件时间线…</div>';
  }
  try {
    const qs = new URLSearchParams({range: eventsRange, limit: '300'});
    if (eventsTypeFilter) qs.set('type', eventsTypeFilter);
    const resp = await fetch(`/api/events?${qs.toString()}`, {signal: controller.signal});
    const data = await resp.json();
    if (eventsRequest !== controller) return;
    if (!resp.ok) throw new Error(data.error || '事件请求失败');
    eventsDataCache = data;
    markEventsSeen(data.latest_ts || 0);
    renderEventsTimeline(data);
  } catch (e) {
    if (e.name === 'AbortError' || eventsRequest !== controller) return;
    if (bodyEl) bodyEl.innerHTML = `<div class="history-empty">事件加载失败：${escapeHtml(e.message)}</div>`;
  } finally {
    if (eventsRequest === controller) eventsRequest = null;
  }
}

function renderEventsTimeline(data) {
  const bodyEl = document.getElementById('events-body');
  if (!bodyEl) return;
  const allEvents = (data && data.events) || [];

  // Collect all selectable host aliases
  const hostSet = new Set();
  if (typeof lastData !== 'undefined' && lastData && Array.isArray(lastData.hosts)) {
    lastData.hosts.forEach(h => { if (h && h.alias) hostSet.add(h.alias); });
  }
  if (typeof serverConfigs !== 'undefined' && Array.isArray(serverConfigs)) {
    serverConfigs.forEach(h => { if (h && h.alias) hostSet.add(h.alias); });
  }
  allEvents.forEach(ev => { if (ev && ev.alias) hostSet.add(ev.alias); });
  const hostList = [...hostSet];
  if (eventsHostFilter && !hostSet.has(eventsHostFilter)) {
    hostList.unshift(eventsHostFilter);
  }

  const filtered = eventsHostFilter
    ? allEvents.filter(ev => ev.alias === eventsHostFilter)
    : allEvents;

  const filterPills = _EVENT_FILTER_TABS.map(tab => {
    const kJs = _clusterEscJsAttr(tab.key);
    return `<button type="button" class="history-gpu-pill${eventsTypeFilter === tab.key ? ' active' : ''}" onclick="setEventsTypeFilter('${kJs}')">${escapeHtml(tab.label)}</button>`;
  }).join('');

  const hostOptions = [
    `<option value="" ${!eventsHostFilter ? 'selected' : ''}>全部主机 (${allEvents.length})</option>`,
    ...hostList.map(a => `<option value="${escapeHtml(a)}" ${eventsHostFilter === a ? 'selected' : ''}>${escapeHtml(a)}</option>`),
  ].join('');

  const toolbarHtml = `
    <div class="events-filter-bar">
      <div class="history-gpu-pills">${filterPills}</div>
      <div style="display:flex;align-items:center;gap:8px">
        <select class="f-select" style="width:180px;padding:5px 9px;font-size:12px" onchange="setEventsHostFilter(this.value)">${hostOptions}</select>
      </div>
    </div>
  `;

  if (!filtered.length) {
    bodyEl.innerHTML = `
      ${toolbarHtml}
      <div class="history-empty">
        当前筛选范围内暂无告警或状态事件。<br>
        <span style="font-size:11.5px;color:var(--text-subtle)">即使未开启 ntfy / Webhook 外部推送，后台也会 24 小时自动在此记录离线恢复、疑似卡死、显卡释放与空间告警。</span>
      </div>
    `;
    return;
  }

  const knownLiveAliases = new Set(
    ((typeof lastData !== 'undefined' && lastData && lastData.hosts) || []).map(h => h.alias)
  );
  if (typeof serverConfigs !== 'undefined' && Array.isArray(serverConfigs)) {
    serverConfigs.forEach(h => { if (h && h.alias) knownLiveAliases.add(h.alias); });
  }

  const cardsHtml = filtered.map(ev => {
    const meta = _EVENT_TYPE_META[ev.event_type] || {icon: '&#128276;', label: ev.event_type || '事件', sev: ev.severity || 'info'};
    const sev = ['critical', 'warning', 'success', 'info'].includes(ev.severity) ? ev.severity : meta.sev;
    const alias = ev.alias || '';
    const aJs = _clusterEscJsAttr(alias);
    const canOpenHistory = alias && knownLiveAliases.has(alias);
    const pushTag = ev.pushed
      ? '<span class="meta-tag" style="color:var(--success-text)">已推送通知</span>'
      : '<span class="meta-tag">本地记录</span>';

    return `
      <div class="event-card sev-${sev}">
        <div class="event-card-head">
          <div class="event-card-title">
            <span>${meta.icon}</span>
            <span>${escapeHtml(ev.title || meta.label)}</span>
            <span class="meta-tag">${escapeHtml(meta.label)}</span>
            ${alias ? `<span class="meta-tag" style="color:var(--local-text)">${escapeHtml(alias)}</span>` : ''}
            ${pushTag}
          </div>
          <div style="display:flex;align-items:center;gap:8px">
            <span class="event-card-time" title="${escapeHtml(_formatClusterFullTime(ev.timestamp))}">${escapeHtml(_formatRelativeTime(ev.timestamp))} · ${escapeHtml(_formatClusterFullTime(ev.timestamp))}</span>
            ${canOpenHistory ? `<button type="button" class="btn-tiny" onclick="closeEventsTimeline(); openHistory('${aJs}');">主机历史</button>` : ''}
          </div>
        </div>
        ${ev.message ? `<div class="event-card-msg">${escapeHtml(ev.message)}</div>` : ''}
      </div>
    `;
  }).join('');

  bodyEl.innerHTML = `${toolbarHtml}<div class="events-list">${cardsHtml}</div>`;
}
