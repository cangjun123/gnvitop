function renderSummary(hosts) {
  const online = hosts.filter(h => h.status === 'ok');
  const totalGPUs = online.reduce((s, h) => s + h.gpus.length, 0);
  const totalFree = online.reduce((s, h) => s + h.gpus.reduce((gs, g) => gs + Math.max(0, g.memory_free_mb || 0), 0), 0);
  const idleGPUs = online.reduce((s, h) => s + h.gpus.filter(g => _gpuAvailable(g)).length, 0);

  document.getElementById('summary-bar').innerHTML = `
    <div class="summary-card">
      <div class="label">在线主机</div>
      <div class="value" style="color:var(--success-text)">${online.length}<span style="color:var(--text-subtle);font-size:15px"> / ${hosts.length}</span></div>
    </div>
    <div class="summary-card">
      <div class="label">GPU 总数</div>
      <div class="value" style="color:var(--local-text)">${totalGPUs}</div>
    </div>
    <div class="summary-card">
      <div class="label">空闲可用 GPU</div>
      <div class="value" style="color:var(--success-text)">${idleGPUs}</div>
    </div>
    <div class="summary-card">
      <div class="label">总空闲显存</div>
      <div class="value" style="color:var(--tpu-text)">${formatMB(totalFree)}</div>
    </div>
  `;
}

function _cardsEscJsAttr(value) {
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

function formatElapsedCompact(secs) {
  if (secs == null || isNaN(secs) || secs <= 0) return '';
  const s = Math.floor(secs);
  if (s >= 86400) return `${Math.floor(s / 86400)}d${Math.floor((s % 86400) / 3600)}h`;
  if (s >= 3600) return `${Math.floor(s / 3600)}h${Math.floor((s % 3600) / 60)}m`;
  if (s >= 60) return `${Math.floor(s / 60)}m`;
  return `${s}s`;
}

function renderProcessUsers(processes, hostUser, hostAlias = '', gpuIndex = null) {
  if (!processes || !processes.length) return '';
  const byUser = {};
  for (const p of processes) {
    const u = p.user || 'unknown';
    if (!byUser[u]) byUser[u] = {mem: 0, maxElapsed: 0, items: []};
    byUser[u].mem += (p.gpu_memory_mb || 0);
    if (p.elapsed_seconds && p.elapsed_seconds > byUser[u].maxElapsed) {
      byUser[u].maxElapsed = p.elapsed_seconds;
    }
    byUser[u].items.push(p);
  }
  const aliasJs = _cardsEscJsAttr(hostAlias || '');
  const tags = Object.entries(byUser).map(([user, info]) => {
    const isCurrent = user === hostUser;
    const cls = isCurrent ? 'user-tag current-user' : 'user-tag';
    const dur = formatElapsedCompact(info.maxElapsed);
    const tipLines = info.items.map(p => {
      const pdur = p.elapsed_seconds ? ` · 已运行 ${formatElapsedCompact(p.elapsed_seconds)}` : '';
      const pmem = p.gpu_memory_mb ? ` · ${formatMB(p.gpu_memory_mb)}` : '';
      const pcmd = (p.command || '').trim();
      return `PID ${p.pid}${pmem}${pdur}${pcmd ? '\n' + pcmd : ''}`;
    });
    const fullTip = `${user}（共 ${formatMB(info.mem)}，点击查看详情/复制命令）\n` + tipLines.join('\n──────────\n');
    const userJs = _cardsEscJsAttr(user);
    const clickAttr = (hostAlias && gpuIndex !== null && gpuIndex !== undefined)
      ? ` onclick="openProcessDetailSheet('${aliasJs}', ${Number(gpuIndex)}, '${userJs}')"`
      : '';
    return `<span class="${cls}" style="cursor:pointer" data-tip="${escapeHtml(fullTip)}"${clickAttr}>${escapeHtml(user)}<span class="user-mem">${formatMB(info.mem)}${dur ? ' · ' + dur : ''}</span></span>`;
  }).join('');
  return `<div class="gpu-users">${tags}</div>`;
}

function openProcessDetailSheet(alias, gpuIndex, targetUser = '') {
  const overlay = document.getElementById('proc-detail-overlay');
  const titleEl = document.getElementById('proc-detail-title');
  const bodyEl = document.getElementById('proc-detail-body');
  if (!overlay || !bodyEl) return;

  const host = (lastData && Array.isArray(lastData.hosts))
    ? lastData.hosts.find(h => h.alias === alias)
    : null;
  const gpu = (host && Array.isArray(host.gpus))
    ? host.gpus.find(g => Number(g.index) === Number(gpuIndex))
    : null;

  const allProcs = (gpu && Array.isArray(gpu.processes)) ? gpu.processes : [];
  const procs = targetUser
    ? allProcs.filter(p => (p.user || 'unknown') === targetUser)
    : allProcs;
  const totalMem = procs.reduce((s, p) => s + (Number(p.gpu_memory_mb) || 0), 0);

  if (titleEl) {
    titleEl.textContent = `${alias} · GPU ${gpuIndex}${targetUser ? ' · ' + targetUser : ''}`;
  }

  const aliasJs = _cardsEscJsAttr(alias || '');
  if (!procs.length) {
    bodyEl.innerHTML = `<div style="color:var(--text-subtle);font-size:13px;padding:14px 4px">该显卡上的目标进程已结束或暂无详细记录。</div>`;
  } else {
    const gpuSummary = gpu
      ? `<div style="font-size:12px;color:var(--text-muted);display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
          <span>${escapeHtml(gpu.name || '')} · 共 ${procs.length} 个进程 · 合计占用 <strong style="color:var(--text-strong)">${formatMB(totalMem)}</strong></span>
          <button type="button" class="btn-tiny" onclick="closeProcessDetailSheet(); openHistory('${aliasJs}');">&#128200; 查看该机 7 天历史</button>
        </div>`
      : '';
    const itemsHtml = procs.map(p => {
      const cmd = String(p.command || '').trim();
      const cmdJs = _cardsEscJsAttr(cmd);
      const dur = p.elapsed_seconds ? ` · 已运行 ${formatElapsedCompact(p.elapsed_seconds)}` : '';
      return `
        <div class="proc-detail-item">
          <div class="proc-detail-meta">
            <span>
              <strong style="color:var(--text-strong)">PID ${escapeHtml(p.pid)}</strong>
              <span class="meta-tag" style="margin-left:6px">${formatMB(p.gpu_memory_mb || 0)}</span>
              <span style="color:var(--text-subtle)">${escapeHtml(dur)}</span>
            </span>
            ${cmd ? `<button type="button" class="btn-tiny" onclick="copyAddressValue('${cmdJs}', '进程命令')">&#128203; 复制命令</button>` : ''}
          </div>
          <div class="proc-cmd-box">${escapeHtml(cmd || '(无命令行参数)')}</div>
        </div>
      `;
    }).join('');
    bodyEl.innerHTML = gpuSummary + itemsHtml;
  }
  overlay.classList.add('open');
}

function closeProcessDetailSheet() {
  const overlay = document.getElementById('proc-detail-overlay');
  if (overlay) overlay.classList.remove('open');
}

function renderGPU(gpu, hostUser, isAllowedForAgent, hostAlias = '') {
  const isTpu = gpu.gpu_utilization_pct < 0;
  const utilKnown = gpu.gpu_utilization_pct != null;
  const tempKnown = gpu.temperature_c != null;
  const memPct = isTpu ? 0 : gpu.memory_usage_pct;
  const gpuPct = isTpu || !utilKnown ? 0 : gpu.gpu_utilization_pct;
  const chipLabel = isTpu ? '芯片' : 'GPU';
  const gpuPctColor = gpuPct < 10 ? 'var(--success-text)' : gpuPct < 50 ? 'var(--warning-text)' : 'var(--error-text)';
  const memLabel = isTpu
    ? `? / ${formatMB(gpu.memory_total_mb)}`
    : `${formatMB(gpu.memory_used_mb)} / ${formatMB(gpu.memory_total_mb)}`;
  const lockTag = isAllowedForAgent === false ? '<span class="gpu-lock-tag" data-tip="此卡在当前任务预设中被设为禁止 Agent 调度">&#128274; 禁调度</span>' : '';
  const stalledMins = Math.max(1, Math.floor((gpu.stalled_seconds || 0) / 60));
  const hangTag = gpu.suspected_hang
    ? `<span class="gpu-hang-tag" data-tip="进程占用了显存，但该卡利用率已连续 ${stalledMins} 分钟为 0%，可能发生了训练死锁 (NCCL hang) 或数据加载卡住">&#9888; 疑似卡死 (0% · ${stalledMins}m)</span>`
    : '';

  if (currentMode === 'compact') {
    return `
      <div class="gpu-item${isAllowedForAgent === false ? ' gpu-locked' : ''}">
        <div class="gpu-title">
          <span class="gpu-name">${chipLabel} ${gpu.index}: ${escapeHtml(gpu.name)}${lockTag}${hangTag}</span>
        </div>
        <div class="bar-container">
          <div class="bar-label">
            <span>HBM</span>
            <span>${memLabel}</span>
          </div>
          ${isTpu ? '' : `<div class="bar-track"><div class="bar-fill ${usageClass(memPct)}" style="width:${memPct}%"></div></div>`}
        </div>
        ${renderProcessUsers(gpu.processes, hostUser, hostAlias, gpu.index)}
      </div>
    `;
  }

  const powerKnown = gpu.power_draw_w != null && gpu.power_draw_w >= 0;
  const fanKnown = gpu.fan_speed_pct != null && gpu.fan_speed_pct >= 0;
  const fanBadge = (!isTpu && fanKnown)
    ? `<span class="meta-tag" data-tip="风扇转速 ${Math.round(gpu.fan_speed_pct)}%">&#127744; ${Math.round(gpu.fan_speed_pct)}%</span>`
    : '';
  const powerValueHtml = powerKnown
    ? (gpu.power_limit_w ? `${Math.round(gpu.power_draw_w)}<span style="font-size:11px;font-weight:500;color:var(--text-subtle)">/${Math.round(gpu.power_limit_w)}W</span>` : `${Math.round(gpu.power_draw_w)}W`)
    : '';

  return `
    <div class="gpu-item${isAllowedForAgent === false ? ' gpu-locked' : ''}">
      <div class="gpu-title">
        <span class="gpu-name">${chipLabel} ${gpu.index}: ${escapeHtml(gpu.name)}${lockTag}${hangTag}</span>
        <span style="display:inline-flex;align-items:center;gap:5px">
          ${fanBadge}
          ${isTpu || !tempKnown ? '' : `<span class="gpu-temp ${tempClass(gpu.temperature_c)}">${gpu.temperature_c}&deg;C</span>`}
        </span>
      </div>
      <div class="bar-container">
        <div class="bar-label">
          <span>${isTpu ? '利用率' : 'GPU 利用率'}</span>
          <span>${isTpu ? 'N/A（需安装 torch_xla）' : utilKnown ? gpuPct + '%' : 'N/A'}</span>
        </div>
        ${isTpu || !utilKnown ? '' : `<div class="bar-track"><div class="bar-fill ${usageClass(gpuPct)}" style="width:${gpuPct}%"></div></div>`}
      </div>
      <div class="bar-container">
        <div class="bar-label">
          <span>HBM 显存</span>
          <span>${memLabel}</span>
        </div>
        ${isTpu ? '' : `<div class="bar-track"><div class="bar-fill ${usageClass(memPct)}" style="width:${memPct}%"></div></div>`}
      </div>
      ${renderProcessUsers(gpu.processes, hostUser, hostAlias, gpu.index)}
      <div class="gpu-stats">
        <div class="stat">
          <div class="stat-value" style="color:var(--text-muted)">${isTpu || !utilKnown ? 'N/A' : `<span style="color:${gpuPctColor}">${gpuPct}%</span>`}</div>
          <div class="stat-label">利用率</div>
        </div>
        <div class="stat">
          <div class="stat-value">${isTpu ? formatMB(gpu.memory_total_mb) : formatMB(gpu.memory_free_mb)}</div>
          <div class="stat-label">${isTpu ? 'HBM 总量' : '空闲显存'}</div>
        </div>
        <div class="stat">
          <div class="stat-value" style="color:var(--text-muted)">${isTpu || !tempKnown ? 'N/A' : `${gpu.temperature_c}&deg;C`}</div>
          <div class="stat-label">温度</div>
        </div>
        ${powerKnown ? `
          <div class="stat">
            <div class="stat-value">${powerValueHtml}</div>
            <div class="stat-label">功耗</div>
          </div>
        ` : ''}
      </div>
    </div>
  `;
}

// Persistent card DOM cache
const _cardCache = new Map();
let _gridMain = null;
let _gridFolded = null;
let _foldedDivider = null;

function _cardElement(alias, html, fresh) {
  const cached = _cardCache.get(alias);
  if (cached && cached.html === html) return cached.el;
  if (cached && cached.el && cached.el.parentElement) {
    cached.el.parentElement.removeChild(cached.el);
  }
  const tpl = document.createElement('template');
  tpl.innerHTML = html.trim();
  const el = tpl.content.firstElementChild;
  if (fresh) el.classList.add('first-render');
  _attachDrag(el);
  _cardCache.set(alias, {el, html});
  return el;
}

function _syncGrid(grid, items) {
  const wanted = new Set(items.map(i => i.alias));
  [...grid.children].forEach(child => {
    if (!wanted.has(child.dataset.alias)) child.remove();
  });
  items.forEach(item => {
    grid.appendChild(_cardElement(item.alias, item.html, item.fresh));
  });
}

function _resetContentSkeleton() {
  _gridMain = null;
  _gridFolded = null;
  _foldedDivider = null;
}

function _matchesDashboardFilters(host) {
  if (activeZoneFilter === '__EPHEMERAL__' && !host.is_ephemeral) return false;
  if (activeZoneFilter === '__UNZONED__' && (host.zone || '').trim() !== '') return false;
  if (activeZoneFilter.startsWith('zone:') && (host.zone || '').trim() !== activeZoneFilter.slice(5)) return false;

  if (hostSearchQuery) {
    const users = (host.gpus || []).flatMap(g => (g.processes || []).map(p => p.user || ''));
    const hay = [host.alias, host.hostname, host.user, host.zone, host.lan_ip, host.tailscale_ip, ...users].join(' ').toLowerCase();
    if (!hay.includes(hostSearchQuery)) return false;
  }
  return true;
}

function renderHosts(hosts) {
  const container = document.getElementById('content');
  if (!hosts.length) {
    if (isFirstRender) return;
    container.innerHTML = '<div class="loading">未找到可监控的主机，点击右上角「管理中心」添加服务器。</div>';
    _resetContentSkeleton();
    _cardCache.clear();
    return;
  }

  let filtered = hosts.filter(_matchesDashboardFilters);
  if (currentMode === 'compact') {
    filtered = filtered.filter(h => h.status === 'ok' || h.status === 'connecting' || (h.system && Object.keys(h.system).length));
  }

  if (!filtered.length) {
    container.innerHTML = '<div class="loading">当前筛选条件下没有匹配的主机。</div>';
    _resetContentSkeleton();
    return;
  }

  if (hostOrder.length) {
    filtered = _applyHostOrder(filtered);
  } else {
    filtered.sort((a, b) => {
      const aCollapsed = collapsedHosts.has(a.alias);
      const bCollapsed = collapsedHosts.has(b.alias);
      if (aCollapsed !== bCollapsed) return aCollapsed - bCollapsed;
      const aHasMe = a.status === 'ok' && a.gpus.some(g => g.processes && g.processes.some(p => p.user === a.user));
      const bHasMe = b.status === 'ok' && b.gpus.some(g => g.processes && g.processes.some(p => p.user === b.user));
      if (aHasMe !== bHasMe) return bHasMe - aHasMe;
      return 0;
    });
  }

  const wasFirst = isFirstRender;
  isFirstRender = false;

  const expanded  = filtered.filter(h => !collapsedHosts.has(h.alias));
  const collapsed = filtered.filter(h =>  collapsedHosts.has(h.alias));

  function renderCard(host) {
    const hostAllowed = getAllowedGpusInActivePreset(host.alias, host.allowed_gpus);
    const hostAgentOn = isHostEnabledInActivePreset(host.alias, host.agent_enabled);
    let body = '';
    const systemHtml = renderSystem(host.system);
    if (host.status === 'ok') {
      const gpuHtml = (host.gpus || []).map(g => {
        const isGpuAllowed = hostAgentOn && (hostAllowed === null || hostAllowed === undefined || hostAllowed.includes(g.index));
        return renderGPU(g, host.user, isGpuAllowed, host.alias);
      }).join('');
      body = systemHtml + gpuHtml;
    } else if (host.status === 'connecting') {
      body = `<div class="connecting-msg"><span class="mini-spinner"></span><span>${escapeHtml(host.error || '正在连接并检测加速器…')}</span></div>`;
    } else if (host.status === 'no_gpu') {
      body = systemHtml + `<div class="no-gpu-msg">${escapeHtml(host.error || '未检测到 GPU')}</div>`;
    } else {
      body = systemHtml + `<div class="error-msg">${escapeHtml(host.error || '连接失败')}</div>`;
    }

    const isLocal = !!host.is_local;
    const isTpu = !!host.is_tpu;
    const isCollapsed = collapsedHosts.has(host.alias);
    const badgeClass = isLocal ? 'badge-local'
      : isTpu ? 'badge-tpu'
      : host.status === 'ok' ? 'badge-ok'
      : host.status === 'connecting' ? 'badge-connecting'
      : host.status === 'no_gpu' ? 'badge-no_gpu'
      : 'badge-error';
    const badgeText = isLocal ? '本机'
      : isTpu ? 'TPU'
      : host.status === 'ok' ? '在线'
      : host.status === 'connecting' ? '连接中'
      : host.status === 'no_gpu' ? '无 GPU'
      : '离线';
    const cardClass = `host-card status-${host.status}${isLocal ? ' is-local' : ''}${isTpu ? ' is-tpu' : ''}${isCollapsed ? ' collapsed' : ''}`;

    const collapsedInfo = (isCollapsed && host.status === 'ok')
      ? isTpu
        ? `<div class="collapsed-info">${host.gpus.length} 个芯片 &nbsp;·&nbsp; ${formatMB(host.gpus[0].memory_total_mb * host.gpus.length)} HBM</div>`
        : `<div class="collapsed-info">${host.gpus.length} 个 GPU &nbsp;·&nbsp; 空闲显存：${formatMB(host.gpus.reduce((s, g) => s + Math.max(0, g.memory_free_mb || 0), 0))}</div>`
      : '';
    const fallbackCollapsedInfo = (isCollapsed && !collapsedInfo && compactSystemText(host.system))
      ? `<div class="collapsed-info">${escapeHtml(compactSystemText(host.system))}</div>`
      : '';

    const aliasJs = _cardsEscJsAttr(host.alias);
    const zoneTag = host.zone ? `<span class="meta-tag">${escapeHtml(host.zone)}</span>` : '';
    const ephTag = formatEphemeralTag(host);
    const showLanSub = host.lan_ip && host.lan_ip !== host.hostname;
    const showTsSub = host.tailscale_ip && (isLocal || host.tailscale_ip !== host.hostname);
    const tsJs = _cardsEscJsAttr(host.tailscale_ip || '');
    const lanJs = _cardsEscJsAttr(host.lan_ip || '');
    const lanPart = showLanSub
      ? ` · <span style="cursor:pointer" data-tip="点击复制局域网 IP: ${escapeHtml(host.lan_ip)}" onclick="copyAddressValue('${lanJs}', '局域网 IP')">内网 ${escapeHtml(host.lan_ip)}</span>`
      : '';
    const tsPart = showTsSub
      ? ` · <span style="cursor:pointer;color:var(--local-text)" data-tip="点击复制 Tailscale 地址: ${escapeHtml(host.tailscale_ip)}" onclick="copyAddressValue('${tsJs}', 'Tailscale 地址')">TS ${escapeHtml(host.tailscale_ip)}</span>`
      : '';

    // Notice: .host-header has NO onclick! Only the explicit .collapse-btn triggers toggleCollapse.
    return `
      <div class="${cardClass}" data-alias="${escapeHtml(host.alias)}">
        <div class="host-header">
          <div class="host-header-left" draggable="false">
            <span class="drag-handle" title="按住拖拽排序">&#8942;&#8942;</span>
            <span class="touch-move-btns">
              <button type="button" class="icon-btn" draggable="false" aria-label="上移卡片" onclick="moveHostCard('${aliasJs}', -1)">&#9650;</button>
              <button type="button" class="icon-btn" draggable="false" aria-label="下移卡片" onclick="moveHostCard('${aliasJs}', 1)">&#9660;</button>
            </span>
            <div style="min-width:0">
              <div class="host-title-row">
                <span class="host-name">${escapeHtml(host.alias)}</span>
                ${zoneTag}${ephTag}
              </div>
              <div class="host-info">${escapeHtml(host.user)}@${escapeHtml(host.hostname)}${host.port ? ':' + host.port : ''}${lanPart}${tsPart}</div>
              ${collapsedInfo || fallbackCollapsedInfo}
            </div>
          </div>
          <div class="host-header-right">
            ${!isLocal ? `<button class="icon-btn" draggable="false" data-tip="复制 ssh ${escapeHtml(host.alias)}" onclick="copySshCmd('${aliasJs}')">&#9000;</button>` : ''}
            <button class="icon-btn" draggable="false" data-tip="编辑此主机配置" onclick="openServerEditor('${aliasJs}')">&#9998;</button>
            <button class="icon-btn history-btn" draggable="false" data-tip="查看 7 天历史趋势" onclick="openHistory('${aliasJs}')">${historyButtonIcon()}</button>
            <button class="watch-btn${watchedHosts.has(host.alias) ? ' watching' : ''}" draggable="false" onclick="toggleWatch('${aliasJs}')">${watchedHosts.has(host.alias) ? '&#128276;' : '&#128277;'}</button>
            <span class="status-badge ${badgeClass}">${badgeText}</span>
            <button class="icon-btn collapse-btn" draggable="false" data-tip="${isCollapsed ? '展开卡片' : '折叠卡片'}" onclick="toggleCollapse('${aliasJs}')">
              <span class="collapse-arrow">&#9660;</span>
            </button>
          </div>
        </div>
        <div class="host-body">${body}</div>
      </div>
    `;
  }

  if (!_gridMain || !container.contains(_gridMain)) {
    container.innerHTML = '';
    _gridMain = document.createElement('div');
    _gridMain.className = 'host-grid';
    container.appendChild(_gridMain);
    _foldedDivider = null;
    _gridFolded = null;
  }

  _syncGrid(_gridMain, expanded.map(h => ({alias: h.alias, html: renderCard(h), fresh: wasFirst})));

  if (collapsed.length) {
    if (!_foldedDivider) {
      _foldedDivider = document.createElement('div');
      _foldedDivider.className = 'folded-divider';
      _foldedDivider.innerHTML = '<span class="folded-label"></span>';
      container.appendChild(_foldedDivider);
    }
    _foldedDivider.firstElementChild.innerHTML = `&#9660; 已折叠 (${collapsed.length})`;
    if (!_gridFolded) {
      _gridFolded = document.createElement('div');
      _gridFolded.className = 'host-grid host-grid-folded';
      container.appendChild(_gridFolded);
    }
    _syncGrid(_gridFolded, collapsed.map(h => ({alias: h.alias, html: renderCard(h), fresh: wasFirst})));
  } else {
    if (_foldedDivider) { _foldedDivider.remove(); _foldedDivider = null; }
    if (_gridFolded) { _gridFolded.remove(); _gridFolded = null; }
  }

  const alive = new Set(hosts.map(h => h.alias));
  _cardCache.forEach((_, alias) => { if (!alive.has(alias)) _cardCache.delete(alias); });
}

// ── Dashboard Filtering, Ordering, Drag & Collapse ──
function setZoneFilter(zone) {
  activeZoneFilter = zone;
  if (lastData) {
    renderZoneFilterBar(lastData.hosts);
    renderHosts(lastData.hosts);
  }
}

function setHostSearch(val) {
  hostSearchQuery = (val || '').trim().toLowerCase();
  if (lastData) renderHosts(lastData.hosts);
}

function collapseAllHosts(collapse) {
  if (!lastData) return;
  if (collapse) {
    lastData.hosts.forEach(h => collapsedHosts.add(h.alias));
  } else {
    collapsedHosts.clear();
  }
  localStorage.setItem('gnvitop-collapsed', JSON.stringify([...collapsedHosts]));
  if (typeof scheduleSaveUiPrefs === 'function') {
    scheduleSaveUiPrefs({collapsed_hosts: [...collapsedHosts]});
  }
  renderHosts(lastData.hosts);
}

function renderZoneFilterBar(hosts) {
  const container = document.getElementById('zone-filter-pills');
  if (!container) return;
  const zoneCounts = new Map();
  let ephemeralCount = 0;
  let unzonedCount = 0;
  (zonesConfig || []).forEach(z => { if (z.name) zoneCounts.set(z.name, 0); });
  (hosts || []).forEach(h => {
    if (h.is_ephemeral) ephemeralCount++;
    const z = (h.zone || '').trim();
    if (z) zoneCounts.set(z, (zoneCounts.get(z) || 0) + 1);
    else unzonedCount++;
  });

  const pills = [
    {key: '__ALL__', label: '全部主机', count: (hosts || []).length},
  ];
  zoneCounts.forEach((count, name) => {
    if (count > 0 || zonesConfig.some(z => z.name === name)) {
      pills.push({key: 'zone:' + name, label: name, count});
    }
  });
  if (ephemeralCount > 0) {
    pills.push({key: '__EPHEMERAL__', label: '⏰ 临时租用', count: ephemeralCount});
  }
  if (zoneCounts.size > 0 && unzonedCount > 0) {
    pills.push({key: '__UNZONED__', label: '未分组', count: unzonedCount});
  }

  if (activeZoneFilter !== '__ALL__' && !pills.some(p => p.key === activeZoneFilter)) {
    activeZoneFilter = '__ALL__';
  }

  container.innerHTML = pills.map(p => `
    <button class="zone-pill${activeZoneFilter === p.key ? ' active' : ''}" onclick="setZoneFilter('${_cardsEscJsAttr(p.key)}')">
      ${escapeHtml(p.label)}<span class="pill-count">${p.count}</span>
    </button>
  `).join('');
}

function _applyHostOrder(list) {
  if (!hostOrder.length) return list;
  const orderMap = {};
  hostOrder.forEach((alias, i) => { orderMap[alias] = i; });
  return [...list].sort((a, b) => {
    const ai = orderMap[a.alias] ?? 9999;
    const bi = orderMap[b.alias] ?? 9999;
    return ai - bi;
  });
}

let _dragSrc = null;
function _attachDrag(card) {
  const handle = card.querySelector('.drag-handle');
  if (handle) {
    handle.setAttribute('draggable', 'true');
    handle.addEventListener('dragstart', e => {
      _dragSrc = card;
      card.classList.add('dragging');
      e.dataTransfer.effectAllowed = 'move';
      e.dataTransfer.setDragImage(card, 0, 0);
      e.stopPropagation();
    });
    handle.addEventListener('dragend', () => {
      card.classList.remove('dragging');
      const grid = card.parentElement;
      if (grid) grid.querySelectorAll('.host-card').forEach(c => c.classList.remove('drag-over'));
      if (grid && grid.classList.contains('host-grid')) {
        const domAliases = [...document.querySelectorAll('#content .host-card')].map(c => c.dataset.alias);
        const rest = hostOrder.filter(a => !domAliases.includes(a));
        hostOrder = [...domAliases, ...rest];
        localStorage.setItem('gnvitop-order', JSON.stringify(hostOrder));
        if (typeof scheduleSaveUiPrefs === 'function') {
          scheduleSaveUiPrefs({host_order: hostOrder});
        }
      }
      _dragSrc = null;
    });
  }
  card.addEventListener('dragover', e => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    const grid = card.parentElement;
    if (_dragSrc && card !== _dragSrc && grid && _dragSrc.parentElement === grid) {
      grid.querySelectorAll('.host-card').forEach(c => c.classList.remove('drag-over'));
      card.classList.add('drag-over');
    }
  });
  card.addEventListener('drop', e => {
    e.preventDefault();
    const grid = card.parentElement;
    if (_dragSrc && _dragSrc !== card && grid && _dragSrc.parentElement === grid) {
      const cards = [...grid.querySelectorAll('.host-card')];
      const srcIdx = cards.indexOf(_dragSrc);
      const dstIdx = cards.indexOf(card);
      if (srcIdx < dstIdx) {
        grid.insertBefore(_dragSrc, card.nextSibling);
      } else {
        grid.insertBefore(_dragSrc, card);
      }
    }
  });
}

function moveHostCard(alias, delta) {
  if (!lastData || !Array.isArray(lastData.hosts) || !delta) return;
  // Build full deterministic alias list in current display order
  const baseList = hostOrder.length
    ? _applyHostOrder(lastData.hosts)
    : [...lastData.hosts].sort((a, b) => {
        const aCollapsed = collapsedHosts.has(a.alias);
        const bCollapsed = collapsedHosts.has(b.alias);
        if (aCollapsed !== bCollapsed) return aCollapsed - bCollapsed;
        const aHasMe = a.status === 'ok' && (a.gpus || []).some(g => g.processes && g.processes.some(p => p.user === a.user));
        const bHasMe = b.status === 'ok' && (b.gpus || []).some(g => g.processes && g.processes.some(p => p.user === b.user));
        if (aHasMe !== bHasMe) return bHasMe - aHasMe;
        return 0;
      });

  const fullOrder = baseList.map(h => h.alias);
  // Swap against the nearest visible neighbor in the same expanded/collapsed section
  const targetCollapsed = collapsedHosts.has(alias);
  const peerGroup = baseList
    .filter(h => _matchesDashboardFilters(h) && collapsedHosts.has(h.alias) === targetCollapsed)
    .map(h => h.alias);
  const peerIdx = peerGroup.indexOf(alias);
  const swapPeerIdx = peerIdx + (delta < 0 ? -1 : 1);
  if (peerIdx < 0 || swapPeerIdx < 0 || swapPeerIdx >= peerGroup.length) return;

  const neighborAlias = peerGroup[swapPeerIdx];
  const idxA = fullOrder.indexOf(alias);
  const idxB = fullOrder.indexOf(neighborAlias);
  if (idxA < 0 || idxB < 0) return;
  fullOrder[idxA] = neighborAlias;
  fullOrder[idxB] = alias;

  hostOrder = fullOrder;
  try { localStorage.setItem('gnvitop-order', JSON.stringify(hostOrder)); } catch (e) {}
  if (typeof scheduleSaveUiPrefs === 'function') {
    scheduleSaveUiPrefs({host_order: hostOrder});
  }
  renderHosts(lastData.hosts);
}

function setNotifyEnabled(enabled) {
  notifyEnabled = !!enabled;
  localStorage.setItem('gnvitop-notify', notifyEnabled);
  document.body.classList.toggle('notify-off', !notifyEnabled);
  if (notifyEnabled && typeof Notification !== 'undefined' && Notification.permission === 'default') {
    Notification.requestPermission();
  }
}

function toggleWatch(alias) {
  if (watchedHosts.has(alias)) watchedHosts.delete(alias);
  else {
    watchedHosts.add(alias);
    if (typeof Notification !== 'undefined' && Notification.permission === 'default') Notification.requestPermission();
  }
  localStorage.setItem('gnvitop-watched', JSON.stringify([...watchedHosts]));
  if (typeof scheduleSaveUiPrefs === 'function') {
    scheduleSaveUiPrefs({watched_hosts: [...watchedHosts]});
  }
  if (lastData) renderHosts(lastData.hosts);
}

function toggleGlobalWatch() {
  if (!lastData) return;
  const aliases = lastData.hosts.map(h => h.alias);
  const allWatched = aliases.length > 0 && aliases.every(a => watchedHosts.has(a));
  if (allWatched) aliases.forEach(a => watchedHosts.delete(a));
  else {
    aliases.forEach(a => watchedHosts.add(a));
    if (typeof Notification !== 'undefined' && Notification.permission === 'default') Notification.requestPermission();
  }
  localStorage.setItem('gnvitop-watched', JSON.stringify([...watchedHosts]));
  if (typeof scheduleSaveUiPrefs === 'function') {
    scheduleSaveUiPrefs({watched_hosts: [...watchedHosts]});
  }
  renderHosts(lastData.hosts);
  showToast(allWatched ? '已取消关注全部主机' : '已关注全部主机的空闲通知');
}

function _gpuAvailable(gpu) {
  const util = gpu.gpu_utilization_pct;
  if (util != null && util < 0) {
    return !gpu.processes || gpu.processes.length === 0;
  }
  return (util == null || util < 10) && gpu.memory_used_mb < gpu.memory_total_mb * 0.1;
}

function checkWatchedNotifications(hosts) {
  if (!notifyEnabled || typeof Notification === 'undefined' || Notification.permission !== 'granted') return;
  hosts.forEach(host => {
    if (!watchedHosts.has(host.alias) || host.status !== 'ok') return;
    host.gpus.forEach(gpu => {
      const key = host.alias + '||' + gpu.index;
      const nowAvail = _gpuAvailable(gpu);
      const wasAvail = prevAvailability[key];
      if (nowAvail && wasAvail === false) {
        new Notification('GPU 空闲 — ' + host.alias, {
          body: 'GPU ' + gpu.index + '（' + gpu.name + '）空闲 ' + Math.round(gpu.memory_free_mb / 1024 * 10) / 10 + ' GB',
          tag: 'gnvitop-' + host.alias + '-' + gpu.index,
        });
      }
      prevAvailability[key] = nowAvail;
    });
  });
}

function toggleCollapse(alias) {
  if (collapsedHosts.has(alias)) collapsedHosts.delete(alias);
  else collapsedHosts.add(alias);
  localStorage.setItem('gnvitop-collapsed', JSON.stringify([...collapsedHosts]));
  if (typeof scheduleSaveUiPrefs === 'function') {
    scheduleSaveUiPrefs({collapsed_hosts: [...collapsedHosts]});
  }
  if (lastData) renderHosts(lastData.hosts);
}

function copySshCmd(alias) {
  copyTextSafe('ssh ' + alias).then(ok => {
    if (ok) showToast(`已复制命令：ssh ${alias}`);
  });
}

function copyAddressValue(val, label) {
  if (!val) return;
  copyTextSafe(val).then(ok => {
    if (ok) showToast(`已复制${label || '地址'}：${val}`);
  });
}

function setInterval_(secs) {
  refreshIntervalSecs = parseInt(secs, 10) || 30;
  localStorage.setItem('gnvitop-interval', String(refreshIntervalSecs));
  setupAutoRefresh();
}

function setAutoRefreshEnabled(enabled) {
  autoRefreshEnabled = !!enabled;
  localStorage.setItem('gnvitop-auto-refresh', String(autoRefreshEnabled));
  setupAutoRefresh();
}

function usageClass(pct) {
  if (pct < 50) return 'usage-low';
  if (pct < 80) return 'usage-mid';
  return 'usage-high';
}

function tempClass(t) {
  if (t < 50) return 'temp-cool';
  if (t < 75) return 'temp-warm';
  return 'temp-hot';
}

function formatMB(mb) {
  if (mb >= 1024) return (mb / 1024).toFixed(1) + ' GB';
  return mb.toFixed(0) + ' MB';
}

function formatBytes(bytes) {
  if (bytes == null || isNaN(bytes)) return 'N/A';
  const gb = bytes / (1024 * 1024 * 1024);
  if (gb >= 1) return gb.toFixed(1) + ' GB';
  const mb = bytes / (1024 * 1024);
  return mb.toFixed(0) + ' MB';
}

function formatEphemeralTag(host) {
  if (!host.is_ephemeral && !host.expires_at) return '';
  if (!host.expires_at) return '<span class="meta-tag ephemeral-ok">临时租用</span>';
  const expMs = Date.parse(host.expires_at);
  if (isNaN(expMs)) return `<span class="meta-tag ephemeral-ok">到期 ${escapeHtml(host.expires_at)}</span>`;
  const remHours = (expMs - Date.now()) / 3600000;
  if (remHours <= 0) return '<span class="meta-tag ephemeral-expired">&#9940; 已到期</span>';
  if (remHours < 1) return `<span class="meta-tag ephemeral-expired">&#9200; 剩 ${Math.max(1, Math.round(remHours * 60))}m</span>`;
  return `<span class="meta-tag ephemeral-ok">&#9200; 剩 ${remHours.toFixed(1)}h</span>`;
}

function renderSystemMetric(name, pct, value, sub) {
  const safePct = Math.max(0, Math.min(100, Number(pct) || 0));
  return `
    <div class="system-metric">
      <div class="system-metric-name">${name}</div>
      <div class="system-metric-value">${value}</div>
      ${sub ? `<div class="system-metric-sub">${sub}</div>` : ''}
      <div class="bar-track" style="margin-top:7px"><div class="bar-fill ${usageClass(safePct)}" style="width:${safePct}%"></div></div>
    </div>
  `;
}

function renderSystem(system) {
  if (!system || (!system.cpu && !system.memory && !system.disk)) return '';
  const items = [];
  if (system.cpu) {
    const c = system.cpu;
    const sub = currentMode === 'compact'
      ? `${c.cores || 0} 核`
      : `${c.cores || 0} 核 · 负载 ${c.load1 ?? 'N/A'} / ${c.load5 ?? 'N/A'} / ${c.load15 ?? 'N/A'}`;
    items.push(renderSystemMetric('CPU', c.usage_pct, `${c.usage_pct ?? 0}%`, sub));
  }
  if (system.memory) {
    const m = system.memory;
    const sub = currentMode === 'compact'
      ? `空闲 ${formatBytes(m.available_bytes)}`
      : `${formatBytes(m.used_bytes)} / ${formatBytes(m.total_bytes)}`;
    items.push(renderSystemMetric('内存', m.usage_pct, `${m.usage_pct ?? 0}%`, sub));
  }
  if (system.disk) {
    const d = system.disk;
    const sub = currentMode === 'compact'
      ? `空闲 ${formatBytes(d.free_bytes)}`
      : `${formatBytes(d.used_bytes)} / ${formatBytes(d.total_bytes)} · ${escapeHtml(d.mount || d.path || '~')}`;
    items.push(renderSystemMetric('硬盘', d.usage_pct, `${d.usage_pct ?? 0}%`, sub));
  }
  if (!items.length) return '';
  return `<div class="system-panel"><div class="system-title">系统资源</div><div class="system-grid">${items.join('')}</div></div>`;
}

function compactSystemText(system) {
  if (!system) return '';
  const parts = [];
  if (system.cpu) parts.push(`CPU ${system.cpu.usage_pct ?? 0}%`);
  if (system.memory) parts.push(`内存 ${system.memory.usage_pct ?? 0}%`);
  if (system.disk) parts.push(`硬盘 ${system.disk.usage_pct ?? 0}%`);
  return parts.join(' · ');
}

function historyButtonIcon() {
  return `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M4 19h16"></path>
    <path d="M5 16l4-5 4 3 6-8"></path>
  </svg>`;
}

// ── Data Fetching & Fast Connecting Poll ──
async function fetchData(force) {
  const url = force ? '/api/refresh' : '/api/gpus';
  const resp = await fetch(url);
  return await resp.json();
}

function scheduleConnectingHostsPoll() {
  clearTimeout(connectingPollTimer);
  if (!lastData || !Array.isArray(lastData.hosts)) return;
  if (!lastData.hosts.some(h => h.status === 'connecting')) return;
  connectingPollTimer = setTimeout(async () => {
    try {
      const data = await fetchData(false);
      if (data && Array.isArray(data.hosts)) {
        if (data.ui_prefs && typeof applyServerUiPrefs === 'function') {
          applyServerUiPrefs(data.ui_prefs, false);
        }
        lastData = data;
        renderSummary(data.hosts);
        renderZoneFilterBar(data.hosts);
        renderHosts(data.hosts);
        if (data.updated_at) updateTime(data.updated_at);
        if (currentManagerTab === 'agent' && document.getElementById('manager-overlay').classList.contains('open')) {
          renderAgentStudio();
          schedulePromptPreview(100);
        }
        if (data.hosts.some(h => h.status === 'connecting')) {
          scheduleConnectingHostsPoll();
        }
      }
    } catch (e) {}
  }, 1500);
}

function initStream() {
  const es = new EventSource('/api/stream');
  const streamingHosts = [];
  let receivedDone = false;

  es.onmessage = function(e) {
    const msg = JSON.parse(e.data);
    if (msg.done) {
      receivedDone = true;
      es.close();
      lastData = {hosts: streamingHosts, updated_at: msg.updated_at};
      updateTime(msg.updated_at);
      renderSummary(streamingHosts);
      renderZoneFilterBar(streamingHosts);
      renderHosts(streamingHosts);
      return;
    }
    streamingHosts.push(msg.host);
    renderSummary(streamingHosts);
    renderZoneFilterBar(streamingHosts);
    renderHosts(streamingHosts);
  };

  es.onerror = function() {
    es.close();
    if (!receivedDone && streamingHosts.length === 0) {
      fetchData(false).then(data => {
        lastData = data;
        renderSummary(data.hosts);
        renderZoneFilterBar(data.hosts);
        renderHosts(data.hosts);
        updateTime(data.updated_at);
      }).catch(() => {
        document.getElementById('content').innerHTML =
          '<div class="loading" style="color:var(--error-text)">无法连接到服务器。</div>';
      });
    }
  };
}

function flashRefreshBtn() {
  const btn = document.getElementById('btn-refresh');
  if (!btn) return;
  btn.classList.remove('refreshing');
  void btn.offsetWidth;
  btn.classList.add('refreshing');
  setTimeout(() => btn.classList.remove('refreshing'), 900);
}

async function refresh() {
  const btn = document.getElementById('btn-refresh');
  if (btn) { btn.disabled = true; btn.textContent = '刷新中…'; }
  flashRefreshBtn();
  try {
    lastData = await fetchData(true);
    if (lastData.ui_prefs && typeof applyServerUiPrefs === 'function') {
      applyServerUiPrefs(lastData.ui_prefs, false);
    }
    renderSummary(lastData.hosts);
    renderZoneFilterBar(lastData.hosts);
    renderHosts(lastData.hosts);
    updateTime(lastData.updated_at);
    if (typeof pollUnreadEventsCount === 'function') pollUnreadEventsCount();
  } catch (e) {
    console.error(e);
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = '&#8635; 刷新'; }
  }
}

function updateTime(ts) {
  if (!ts) return;
  const d = new Date(ts * 1000);
  document.getElementById('update-time').textContent = '更新于 ' + d.toLocaleTimeString();
}

function _pullCachedAndRender() {
  fetchData(false).then(data => {
    if (data.ui_prefs && typeof applyServerUiPrefs === 'function') {
      applyServerUiPrefs(data.ui_prefs, false);
    }
    lastData = data;
    renderSummary(data.hosts);
    renderZoneFilterBar(data.hosts);
    renderHosts(data.hosts);
    updateTime(data.updated_at);
    checkWatchedNotifications(data.hosts);
    scheduleConnectingHostsPoll();
    if (typeof pollUnreadEventsCount === 'function') pollUnreadEventsCount();
  }).catch(() => {});
}

function setupAutoRefresh() {
  clearInterval(autoRefreshTimer);
  if (!autoRefreshEnabled) return;
  autoRefreshTimer = setInterval(() => {
    // Save WebView CPU/GPU when tray window is minimized/hidden (backend warmer & ntfy still run 24/7!)
    if (document.hidden && !notifyEnabled) return;
    flashRefreshBtn();
    _pullCachedAndRender();
  }, refreshIntervalSecs * 1000);
}

// Instant refresh from warm backend cache the moment tray window is shown again
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && autoRefreshEnabled) {
    _pullCachedAndRender();
  }
});

async function init() {
  setTheme(currentTheme);
  setMode(currentMode);
  document.body.classList.toggle('notify-off', !notifyEnabled);
  await loadServerConfigs();
  if (typeof pollUnreadEventsCount === 'function') pollUnreadEventsCount();

  try {
    const cached = await fetchData(false);
    if (cached.ui_prefs && typeof applyServerUiPrefs === 'function') {
      applyServerUiPrefs(cached.ui_prefs, false);
    }
    if (cached.hosts && cached.hosts.length > 0 && cached.updated_at > 0) {
      lastData = cached;
      renderSummary(cached.hosts);
      renderZoneFilterBar(cached.hosts);
      renderHosts(cached.hosts);
      updateTime(cached.updated_at);
      scheduleConnectingHostsPoll();
      return;
    }
  } catch (e) {}

  initStream();
}

init();
setupAutoRefresh();
