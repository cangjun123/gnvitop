// ── Tab 1: Server Management Master-Detail ──
function renderServerSidebar() {
  const container = document.getElementById('srv-sidebar-list');
  if (!container) return;
  const q = (document.getElementById('srv-list-search')?.value || '').trim().toLowerCase();
  if (!serverConfigs.length) {
    container.innerHTML = '<div style="padding:18px 10px;font-size:12px;color:var(--text-subtle);text-align:center">暂无远程服务器，点击上方「+ 新增服务器」或「导入 SSH」。</div>';
    return;
  }
  const rows = serverConfigs.map((h, idx) => ({h, idx})).filter(({h}) => {
    if (!q) return true;
    const liveH = (lastData?.hosts || []).find(x => x.alias === h.alias);
    return [h.alias, h.hostname, h.user, h.zone, h.lan_ip, h.tailscale_ip, liveH?.tailscale_ip].some(v => String(v || '').toLowerCase().includes(q));
  });
  if (!rows.length) {
    container.innerHTML = '<div style="padding:18px 10px;font-size:12px;color:var(--text-subtle);text-align:center">没有匹配的服务器</div>';
    return;
  }
  container.innerHTML = rows.map(({h, idx}) => {
    const sel = idx === selectedServerIndex ? ' selected' : '';
    const dis = h.enabled === false ? ' disabled-srv' : '';
    const sub = `${h.user ? h.user + '@' : ''}${h.hostname || '未填主机地址'}:${h.port || 22}`;
    const zoneBadge = h.zone ? `<span class="meta-tag">${escapeHtml(h.zone)}</span>` : '';
    const ephBadge = h.is_ephemeral ? `<span class="meta-tag ephemeral-ok">租</span>` : '';
    return `
      <div class="srv-item${sel}${dis}" onclick="selectServerItem(${idx})">
        <div class="srv-item-main">
          <div class="srv-item-title">
            <span>${escapeHtml(h.alias || '未命名')}</span>
            ${zoneBadge}${ephBadge}
          </div>
          <div class="srv-item-sub">${escapeHtml(sub)}</div>
        </div>
        <label class="toggle-switch" onclick="event.stopPropagation()" data-tip="启用 / 暂停监控此服务器">
          <input type="checkbox" ${h.enabled !== false ? 'checked' : ''} onchange="updateSrv(${idx}, 'enabled', this.checked); renderServerSidebar();">
          <span class="toggle-knob"></span>
        </label>
      </div>
    `;
  }).join('');
}

function selectServerItem(idx) {
  selectedServerIndex = idx;
  renderServerSidebar();
  renderServerDetail();
}

function renderServerDetail() {
  const pane = document.getElementById('srv-detail-pane');
  if (!pane) return;
  const idx = selectedServerIndex;
  const host = serverConfigs[idx];
  if (!host) {
    pane.innerHTML = '<div style="padding:60px 20px;text-align:center;color:var(--text-subtle)">请在左侧选择一台服务器，或点击「+ 新增服务器」。</div>';
    return;
  }
  const metrics = normalizeMetricConfig(host.metrics || metricSettings);
  const egress = host.egress_mode || (host.tunnel_enabled ? 'tunnel' : 'direct');
  const liveHost = (lastData?.hosts || []).find(x => x.alias === host.alias);
  const autoTsIp = (liveHost && (liveHost.auto_tailscale_ip || liveHost.tailscale_ip)) || '';
  const peerOptions = serverConfigs
    .filter((_, i) => i !== idx)
    .map(p => `<option value="${escapeHtml(p.alias)}" ${host.egress_peer === p.alias ? 'selected' : ''}>${escapeHtml(p.alias)}${p.lan_ip ? ' (' + escapeHtml(p.lan_ip) + ')' : (p.hostname ? ' (' + escapeHtml(p.hostname) + ')' : '')}</option>`)
    .join('');

  const tStatus = tunnelStatuses[host.alias];
  let tunnelInfoHtml = '';
  if ((egress === 'tunnel' || host.tunnel_enabled) && tStatus) {
    if (tStatus.status === 'running') {
      tunnelInfoHtml = `<div class="field-hint" style="color:var(--success-text)">隧道运行中：远端 127.0.0.1:${tStatus.port} → 本机:${tStatus.port}</div>`;
    } else if (tStatus.status === 'reconnecting') {
      tunnelInfoHtml = `<div class="field-hint" style="color:var(--error-text)">隧道重连中：${escapeHtml(tStatus.error || '连接断开')}</div>`;
    }
  }

  pane.innerHTML = `
    <div class="detail-head">
      <div>
        <div style="font-size:17px;font-weight:700;color:var(--text-strong)" id="detail-host-heading">${escapeHtml(host.alias || '新服务器')}</div>
        <div style="font-size:12px;color:var(--text-subtle)">编辑连接参数、网段借道关系与默认训练环境（按 Ctrl+S 或右上角按钮保存）</div>
      </div>
      <div class="detail-actions">
        <button class="btn-secondary" id="btn-test-srv" onclick="testServerConfig(${idx})">&#9889; 测试连接</button>
        <button class="btn-secondary" onclick="refreshSingleHostNow('${escapeJsAttr(host.alias)}')" data-tip="立即单独探测并刷新该机器监控卡片">&#8635; 单机快刷</button>
        <button class="btn-secondary" onclick="cloneServerConfig(${idx})" data-tip="复制当前机器的网段、用户、密钥、环境设置以快速添加同网段机器">&#128203; 克隆此机</button>
        <button class="btn-secondary btn-danger" onclick="removeServerConfig(${idx})">&#128465; 删除</button>
      </div>
    </div>

    <div class="test-banner" id="srv-test-banner"></div>

    <div class="form-section">
      <div class="form-section-title">
        <span>1. SSH 连接与硬件监控</span>
        <label class="toggle-switch">
          <input type="checkbox" ${host.enabled !== false ? 'checked' : ''} onchange="updateSrv(${idx}, 'enabled', this.checked); renderServerSidebar();">
          <span class="toggle-knob"></span>
          <span class="toggle-label">启用监控</span>
        </label>
      </div>
      <div class="form-grid">
        <div class="field">
          <label>服务器别名 (Alias，用作 SSH 与看板标识)</label>
          <input class="f-input" value="${escapeHtml(host.alias)}" oninput="updateSrv(${idx}, 'alias', this.value); updateDetailHeading(this.value);">
        </div>
        <div class="field">
          <label>连接地址 (HostName / Tailscale IP / 公网域名)</label>
          <input class="f-input" value="${escapeHtml(host.hostname)}" placeholder="例如 100.64.0.12 或 192.168.1.10" oninput="updateSrv(${idx}, 'hostname', this.value)">
        </div>
        <div class="field">
          <label>SSH 用户名</label>
          <input class="f-input" value="${escapeHtml(host.user)}" placeholder="root / ubuntu / alice" oninput="updateSrv(${idx}, 'user', this.value)">
        </div>
        <div class="field">
          <label>SSH 端口</label>
          <input class="f-input" type="number" min="1" max="65535" value="${escapeHtml(host.port || 22)}" oninput="updateSrv(${idx}, 'port', this.value)">
        </div>
        <div class="field">
          <label>私钥文件路径 (IdentityFile，留空走默认密钥)</label>
          <input class="f-input" value="${escapeHtml(host.identity_file)}" placeholder="~/.ssh/id_rsa" oninput="updateSrv(${idx}, 'identity_file', this.value)">
        </div>
        <div class="field">
          <label>SSH 密码 ${host.has_password ? '（已加密保存，不改请留空）' : '（可选）'}</label>
          <input class="f-input" type="password" value="${escapeHtml(host.password || '')}" placeholder="${host.has_password ? '留空保留原密码' : '免密登录无需填写'}" oninput="updateSrv(${idx}, 'password', this.value)">
        </div>
        <div class="field">
          <label>ProxyJump 跳板机别名（可选）</label>
          <input class="f-input" value="${escapeHtml(host.proxy_jump)}" placeholder="bastion-host" oninput="updateSrv(${idx}, 'proxy_jump', this.value)">
        </div>
        <div class="field">
          <label>ProxyCommand（可选）</label>
          <input class="f-input" value="${escapeHtml(host.proxy_command)}" placeholder="ssh -W %h:%p jump" oninput="updateSrv(${idx}, 'proxy_command', this.value)">
        </div>
        <div class="field">
          <label>磁盘监控目录</label>
          <input class="f-input" value="${escapeHtml(host.disk_path || '~')}" placeholder="~, /, /data" oninput="updateSrv(${idx}, 'disk_path', this.value)">
        </div>
        <div class="field">
          <label>采集指标</label>
          <div style="display:flex;gap:12px;flex-wrap:wrap;padding-top:5px">
            ${['gpu', 'cpu', 'memory', 'disk'].map(k => `
              <label class="toggle-switch">
                <input type="checkbox" ${metrics[k] !== false ? 'checked' : ''} onchange="updateSrvMetric(${idx}, '${k}', this.checked)">
                <span class="toggle-knob"></span>
                <span class="toggle-label">${{gpu:'GPU',cpu:'CPU',memory:'内存',disk:'硬盘'}[k]}</span>
              </label>
            `).join('')}
          </div>
        </div>
      </div>
    </div>

    <div class="form-section">
      <div class="form-section-title">
        <span>2. 网络拓扑、外网限速借道与 Agent 训练环境</span>
      </div>
      <div class="form-grid">
        <div class="field">
          <label>所属网段 / 分组 (Zone)</label>
          <input class="f-input" list="zones-datalist" value="${escapeHtml(host.zone)}" placeholder="例如：网段A、网段B、临时租用" oninput="updateSrv(${idx}, 'zone', this.value); renderServerSidebar();">
          <span class="field-hint">同网段机器可走局域网高速互传；跨网段走 ModelScope。</span>
        </div>
        <div class="field">
          <label>同网段局域网内网 IP（选填）</label>
          <input class="f-input" value="${escapeHtml(host.lan_ip)}" placeholder="例如：192.168.2.25（供同网段 rsync 或作代理源）" oninput="updateSrv(${idx}, 'lan_ip', this.value)">
          <span class="field-hint">同网段机器互访、免密打通与借道代理优先走该内网 IP。</span>
        </div>
        <div class="field full">
          <label>Tailscale 地址 / IP（选填，留空可由探针自动识别）</label>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <input class="f-input" style="flex:1;min-width:240px" value="${escapeHtml(host.tailscale_ip || '')}" placeholder="${autoTsIp ? '已自动识别：' + escapeHtml(autoTsIp) + '（留空即自动使用，也可手填覆盖）' : '例如：100.88.1.12（连接地址填了局域网 IP 时可在此单独记录 Tailscale 地址）'}" oninput="updateSrv(${idx}, 'tailscale_ip', this.value)">
            ${(!host.tailscale_ip && autoTsIp) ? `<button type="button" class="btn-secondary" onclick="updateSrv(${idx}, 'tailscale_ip', '${escapeJsAttr(autoTsIp)}'); renderServerDetail();">填入自动识别值 (${escapeHtml(autoTsIp)})</button>` : ''}
            ${(host.tailscale_ip || autoTsIp) ? `<button type="button" class="btn-secondary" onclick="copyAddressValue('${escapeJsAttr(host.tailscale_ip || autoTsIp)}', 'Tailscale 地址')">复制 TS 地址</button>` : ''}
          </div>
          <span class="field-hint">跨网段免密互通、看板卡片展示与 Agent 提示词变量 <code>{{tailscale_ip}}</code> 均会自动读取此地址。</span>
        </div>

        <div class="field full">
          <label>外网连接与限速借道方式</label>
          <select class="f-select" onchange="updateSrvEgressMode(${idx}, this.value)">
            <option value="direct" ${egress === 'direct' ? 'selected' : ''}>直连外网（不限速，无需挂代理）</option>
            <option value="peer_proxy" ${egress === 'peer_proxy' ? 'selected' : ''}>借道同网段另一台主机代理绕过限速（推荐跨网段限速机使用）</option>
            <option value="zone_proxy" ${egress === 'zone_proxy' ? 'selected' : ''}>使用所属网段统一配置的出口代理</option>
            <option value="tunnel" ${egress === 'tunnel' ? 'selected' : ''}>SSH 反向隧道转发本机代理（ssh -R 服务器端口 → 运行 gnvitop 的本机端口）</option>
            <option value="custom_proxy" ${egress === 'custom_proxy' ? 'selected' : ''}>自定义 HTTP/HTTPS 代理 URL</option>
          </select>
        </div>

        ${egress === 'peer_proxy' ? `
          <div class="field">
            <label>选择借道的同网段代理主机</label>
            <select class="f-select" onchange="updateSrv(${idx}, 'egress_peer', this.value)">
              <option value="">-- 请选择主机 --</option>
              ${peerOptions}
            </select>
            <span class="field-hint">优先取该主机的「局域网内网 IP」拼接代理环境变量。</span>
          </div>
          <div class="field">
            <label>该主机上的代理端口</label>
            <input class="f-input" type="number" min="1" max="65535" value="${escapeHtml(host.egress_port || 7890)}" oninput="updateSrv(${idx}, 'egress_port', this.value)">
          </div>
        ` : ''}

        ${egress === 'tunnel' ? `
          <div class="field full">
            <label>SSH 反向映射端口（在远端监听 127.0.0.1:端口 并转发回本机同端口）</label>
            <div style="display:flex;align-items:center;gap:12px">
              <input class="f-input" style="width:140px" type="number" min="1" max="65535" value="${escapeHtml(host.tunnel_port || 7890)}" oninput="updateSrv(${idx}, 'tunnel_port', this.value)">
              <span class="field-hint">保存后 gnvitop 会自动维护该 SSH 反向隧道连接。</span>
            </div>
            ${tunnelInfoHtml}
          </div>
        ` : ''}

        ${egress === 'custom_proxy' ? `
          <div class="field full">
            <label>自定义代理地址</label>
            <input class="f-input" value="${escapeHtml(host.egress_proxy_url)}" placeholder="http://192.168.2.1:7890" oninput="updateSrv(${idx}, 'egress_proxy_url', this.value)">
          </div>
        ` : ''}

        <div class="field">
          <label>Python / Conda 环境路径（供 Agent 启动训练）</label>
          <input class="f-input" value="${escapeHtml(host.python_env)}" placeholder="例如：/opt/conda/envs/train/bin/python" oninput="updateSrv(${idx}, 'python_env', this.value)">
        </div>
        <div class="field">
          <label>推荐训练工作目录</label>
          <input class="f-input" value="${escapeHtml(host.workdir)}" placeholder="例如：/data/agent_runs" oninput="updateSrv(${idx}, 'workdir', this.value)">
        </div>

        <div class="field">
          <label>机器租用性质</label>
          <div style="padding-top:6px">
            <label class="toggle-switch">
              <input type="checkbox" ${host.is_ephemeral ? 'checked' : ''} onchange="updateSrv(${idx}, 'is_ephemeral', this.checked); renderServerSidebar(); renderServerDetail();">
              <span class="toggle-knob"></span>
              <span class="toggle-label">这是临时租用服务器（显示到期提醒）</span>
            </label>
          </div>
        </div>
        <div class="field">
          <label>租用到期时间（选填，支持到期前 ntfy 预警）</label>
          <input class="f-input" type="datetime-local" value="${escapeHtml((host.expires_at || '').slice(0, 16))}" oninput="updateSrv(${idx}, 'expires_at', this.value)">
        </div>

        <div class="field full">
          <label>给 Agent 的单机特别说明 / 备注（选填）</label>
          <input class="f-input" value="${escapeHtml(host.agent_note)}" placeholder="例如：根分区较小请勿往 ~ 写大文件；已缓存 Qwen2.5 底座在 /data/models" oninput="updateSrv(${idx}, 'agent_note', this.value)">
        </div>
      </div>
    </div>
  `;
}

function updateDetailHeading(alias) {
  const h = document.getElementById('detail-host-heading');
  if (h) h.textContent = alias || '新服务器';
  renderServerSidebar();
}

function updateSrv(index, field, value) {
  if (!serverConfigs[index]) return;
  serverConfigs[index][field] = value;
  markDirty(true);
}

function updateSrvEgressMode(index, mode) {
  if (!serverConfigs[index]) return;
  serverConfigs[index].egress_mode = mode;
  serverConfigs[index].tunnel_enabled = (mode === 'tunnel');
  markDirty(true);
  renderServerDetail();
}

function updateSrvMetric(index, key, enabled) {
  if (!serverConfigs[index]) return;
  serverConfigs[index].metrics = normalizeMetricConfig(serverConfigs[index].metrics || metricSettings);
  serverConfigs[index].metrics[key] = !!enabled;
  markDirty(true);
}

function addServerConfig() {
  let n = serverConfigs.length + 1;
  while (serverConfigs.some(h => h.alias === 'server-' + n)) n++;
  serverConfigs.push({
    alias: 'server-' + n,
    hostname: '',
    user: '',
    port: 22,
    identity_file: '',
    password: '',
    proxy_jump: '',
    proxy_command: '',
    enabled: true,
    disk_path: '~',
    metrics: normalizeMetricConfig(metricSettings),
    tunnel_enabled: false,
    tunnel_port: 7890,
    zone: '',
    lan_ip: '',
    tailscale_ip: '',
    egress_mode: 'direct',
    egress_peer: '',
    egress_port: 7890,
    egress_proxy_url: '',
    python_env: '',
    workdir: '',
    is_ephemeral: false,
    expires_at: '',
    agent_enabled: true,
    allowed_gpus: null,
    agent_note: '',
  });
  selectedServerIndex = serverConfigs.length - 1;
  markDirty(true);
  renderServerSidebar();
  renderServerDetail();
}

function cloneServerConfig(index) {
  const src = serverConfigs[index];
  if (!src) return;
  const copy = deepClone(src);
  let n = 2;
  while (serverConfigs.some(h => h.alias === `${src.alias}-${n}`)) n++;
  copy.alias = `${src.alias}-${n}`;
  copy.lan_ip = '';
  copy.tailscale_ip = '';
  serverConfigs.splice(index + 1, 0, copy);
  selectedServerIndex = index + 1;
  markDirty(true);
  renderServerSidebar();
  renderServerDetail();
  showToast('已克隆机器配置，请修改连接地址后点击右上角保存');
}

async function removeServerConfig(index) {
  const host = serverConfigs[index];
  if (!host) return;
  if (!(await uiConfirm(`确定要移除服务器 "${host.alias}" 吗？（需点击右上角「保存全部设置」正式生效）`))) return;
  serverConfigs.splice(index, 1);
  if (selectedServerIndex >= serverConfigs.length) {
    selectedServerIndex = Math.max(0, serverConfigs.length - 1);
  }
  markDirty(true);
  renderServerSidebar();
  renderServerDetail();
}

async function testServerConfig(index) {
  const host = serverConfigs[index];
  if (!host) return;
  const btn = document.getElementById('btn-test-srv');
  const banner = document.getElementById('srv-test-banner');
  if (btn) { btn.disabled = true; btn.textContent = '正在连接测试…'; }
  if (banner) { banner.className = 'test-banner show'; banner.textContent = `正在通过 SSH 连接 ${host.hostname || host.alias} …`; }
  try {
    const resp = await fetch('/api/config/test', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({host: serializeHostForSave(host)}),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || '请求失败');
    if (!banner) return;
    if (data.status === 'ok') {
      const count = (data.gpus || []).length;
      const first = data.gpus && data.gpus[0] ? data.gpus[0].name : '';
      banner.className = 'test-banner show ok';
      banner.textContent = `连接成功！检测到 ${count} 个加速器${first ? '（' + first + '）' : ''}`;
    } else if (data.status === 'no_gpu') {
      banner.className = 'test-banner show warn';
      banner.textContent = `SSH 连接成功，但未检测到 GPU/TPU：${data.error || ''}`;
    } else {
      banner.className = 'test-banner show fail';
      banner.textContent = `连接失败：${data.error || '未知错误'}`;
    }
  } catch (e) {
    if (banner) { banner.className = 'test-banner show fail'; banner.textContent = '测试出错：' + e.message; }
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = '&#9889; 测试连接'; }
  }
}

async function refreshSingleHostNow(alias) {
  if (!alias) return;
  if (hasUnsavedChanges) {
    const ok = await saveAllConfigs(true);
    if (!ok) return;
  }
  showToast(`正在刷新 ${alias} …`);
  try {
    const resp = await fetch('/api/refresh/' + encodeURIComponent(alias), {method: 'POST'});
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || '刷新失败');
    if (Array.isArray(data.hosts)) {
      lastData = {hosts: data.hosts, updated_at: data.updated_at};
      renderSummary(lastData.hosts);
      renderZoneFilterBar(lastData.hosts);
      renderHosts(lastData.hosts);
      updateTime(data.updated_at);
    }
    showToast(`${alias} 刷新完成`);
  } catch (e) {
    showToast(`刷新失败：${e.message}`);
  }
}

async function refreshTunnelStatuses() {
  try {
    const resp = await fetch('/api/tunnels');
    const data = await resp.json();
    tunnelStatuses = data.tunnels || {};
  } catch (e) {}
}

// ── Quick Paste SSH Command Importer ──
function parseQuickSshCommand(raw) {
  const text = String(raw || '').trim();
  if (!text) return null;
  let user = '';
  let hostname = '';
  let port = 22;
  let identity_file = '';
  let proxy_jump = '';

  // ssh://[user@]host[:port]
  if (/^ssh:\/\//i.test(text)) {
    try {
      const u = new URL(text);
      hostname = u.hostname || '';
      user = decodeURIComponent(u.username || '');
      port = u.port ? parseInt(u.port, 10) : 22;
    } catch (e) {
      return null;
    }
  } else {
    const tokens = (text.match(/(?:[^\s"']+|"[^"]*"|'[^']*')+/g) || []).map(t => t.replace(/^['"]|['"]$/g, ''));
    let i = 0;
    if (tokens[0] && tokens[0].toLowerCase() === 'ssh') i = 1;
    while (i < tokens.length) {
      const tok = tokens[i];
      if (tok === '-p' && tokens[i + 1]) { port = parseInt(tokens[i + 1], 10) || 22; i += 2; continue; }
      if (/^-p\d+$/.test(tok)) { port = parseInt(tok.slice(2), 10) || 22; i++; continue; }
      if (tok === '-l' && tokens[i + 1]) { user = tokens[i + 1]; i += 2; continue; }
      if (tok === '-i' && tokens[i + 1]) { identity_file = tokens[i + 1]; i += 2; continue; }
      if (tok === '-J' && tokens[i + 1]) { proxy_jump = tokens[i + 1]; i += 2; continue; }
      if (tok === '-o' && tokens[i + 1]) { i += 2; continue; }
      if (tok.startsWith('-')) { i++; continue; }
      if (!hostname) {
        let target = tok;
        if (target.includes('@')) {
          const atIdx = target.lastIndexOf('@');
          user = target.slice(0, atIdx);
          target = target.slice(atIdx + 1);
        }
        if (/^[^:]+:\d+$/.test(target)) {
          const colIdx = target.lastIndexOf(':');
          port = parseInt(target.slice(colIdx + 1), 10) || port;
          target = target.slice(0, colIdx);
        }
        hostname = target;
      }
      i++;
    }
  }
  if (!hostname) return null;

  let baseAlias = hostname.split('.')[0].toLowerCase().replace(/[^a-z0-9_-]/g, '-');
  if (/seetacloud|autodl/i.test(hostname)) baseAlias = 'autodl';
  else if (/^\d+$/.test(baseAlias)) baseAlias = 'srv-' + hostname.split('.').slice(-1)[0];
  let suggestedAlias = port !== 22 ? `${baseAlias}-${port}` : baseAlias;
  let suffix = 2;
  while (serverConfigs.some(h => h.alias === suggestedAlias)) {
    suggestedAlias = `${baseAlias}-${port !== 22 ? port + '-' : ''}${suffix++}`;
  }
  return {hostname, user: user || 'root', port, identity_file, proxy_jump, suggestedAlias};
}

function setQuickSshDurationHours(hours) {
  const d = new Date(Date.now() + hours * 3600000);
  const pad = n => String(n).padStart(2, '0');
  const localIso = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  const el = document.getElementById('qssh-expires');
  if (el) el.value = localIso;
  const chk = document.getElementById('qssh-ephemeral');
  if (chk) chk.checked = true;
}

function openQuickSshModal() {
  document.getElementById('qssh-cmd').value = '';
  document.getElementById('qssh-alias').value = '';
  document.getElementById('qssh-password').value = '';
  document.getElementById('qssh-parsed-hint').textContent = '支持自动识别 -p 端口、user@host、-i 私钥路径与 -J 跳板机';
  setQuickSshDurationHours(24);
  document.getElementById('quick-ssh-overlay').classList.add('open');
  setTimeout(() => document.getElementById('qssh-cmd').focus(), 20);
}

function closeQuickSshModal() {
  document.getElementById('quick-ssh-overlay')?.classList.remove('open');
}

function onQuickSshInput(val) {
  const parsed = parseQuickSshCommand(val);
  const hint = document.getElementById('qssh-parsed-hint');
  const aliasEl = document.getElementById('qssh-alias');
  if (!parsed) {
    if (hint) hint.textContent = '等待粘贴有效 SSH 命令或地址…';
    return;
  }
  if (hint) {
    hint.style.color = 'var(--success-text)';
    hint.textContent = `已解析：用户 ${parsed.user} · 主机 ${parsed.hostname} · 端口 ${parsed.port}${parsed.proxy_jump ? ' · 跳板 ' + parsed.proxy_jump : ''}`;
  }
  if (aliasEl && (!aliasEl.value || aliasEl.dataset.auto === '1')) {
    aliasEl.value = parsed.suggestedAlias;
    aliasEl.dataset.auto = '1';
  }
}

document.getElementById('qssh-alias')?.addEventListener('input', function() {
  this.dataset.auto = '0';
});

async function submitQuickSshAdd() {
  const raw = document.getElementById('qssh-cmd').value;
  const parsed = parseQuickSshCommand(raw);
  if (!parsed) {
    showToast('无法解析 SSH 命令，请检查格式（如 ssh -p 22 root@1.2.3.4）');
    return;
  }
  const alias = (document.getElementById('qssh-alias').value || parsed.suggestedAlias).trim();
  const zone = (document.getElementById('qssh-zone').value || '').trim();
  const password = document.getElementById('qssh-password').value || '';
  const isEphemeral = document.getElementById('qssh-ephemeral').checked;
  const expiresAt = isEphemeral ? (document.getElementById('qssh-expires').value || '') : '';

  serverConfigs.push({
    alias,
    hostname: parsed.hostname,
    user: parsed.user,
    port: parsed.port,
    identity_file: parsed.identity_file,
    password,
    proxy_jump: parsed.proxy_jump,
    proxy_command: '',
    enabled: true,
    disk_path: '~',
    metrics: normalizeMetricConfig(metricSettings),
    tunnel_enabled: false,
    tunnel_port: 7890,
    zone,
    lan_ip: '',
    tailscale_ip: '',
    egress_mode: 'direct',
    egress_peer: '',
    egress_port: 7890,
    egress_proxy_url: '',
    python_env: '',
    workdir: '',
    is_ephemeral: isEphemeral,
    expires_at: expiresAt,
    agent_enabled: true,
    allowed_gpus: null,
    agent_note: '',
  });
  selectedServerIndex = serverConfigs.length - 1;
  closeQuickSshModal();
  markDirty(true);
  renderServerSidebar();
  renderServerDetail();
  await saveAllConfigs(false);
}

// ── Tab 1.5: SSH Passwordless Mesh Connectivity Matrix ──
function renderMeshPane() {
  const pane = document.getElementById('mesh-pane-content');
  if (!pane) return;
  const masterName = agentConfig.master_host || 'localhost';

  let tableHtml = '';
  if (meshLoading) {
    tableHtml = `<div class="form-section" style="text-align:center;padding:42px 16px;color:var(--local-text)">
      <div class="spinner" style="width:22px;height:22px;border-width:2px"></div>
      <div>正在并发探测各节点间的 SSH 免密访问与别名配置情况…</div>
    </div>`;
  } else if (!meshState) {
    tableHtml = `<div class="form-section" style="text-align:center;padding:38px 16px;color:var(--text-subtle)">
      点击上方 <strong>「&#128269; 检测免密互通状态」</strong> 查看各服务器互相之间的免密登录与 SSH 别名配置情况。<br>
      <span style="font-size:12px">遇到尚未免密的节点对，直接点击对应单元格或顶部批量按钮即可自动读取源机公钥、写入目标机 <code>authorized_keys</code> 并同步 <code>~/.ssh/config</code>。</span>
    </div>`;
  } else {
    const targets = meshState.targets || [];
    const matrix = meshState.matrix || {};
    const nodesMeta = new Map((meshState.nodes || []).map(n => [n.alias, n]));
    const sourceAliases = Object.keys(matrix);
    if (!sourceAliases.length || !targets.length) {
      tableHtml = `<div class="form-section" style="text-align:center;padding:30px;color:var(--text-subtle)">当前筛选范围内没有需要配对的远程服务器。</div>`;
    } else {
      const statusLabels = {
        alias_ok: ['&#128994; 别名已通', 'st-alias_ok', false],
        ip_ok: ['&#128993; 缺别名(点此补齐)', 'st-ip_ok', true],
        auth_needed: ['&#128992; 未免密(点此打通)', 'st-auth_needed', true],
        unreachable: ['&#128308; 网络不通', 'st-unreachable', true],
        source_offline: ['&#9898; 源机不可连', 'st-source_offline', false],
      };
      const headCols = targets.map(t => {
        const tm = nodesMeta.get(t);
        const z = tm && tm.zone ? `<div style="font-size:10px;font-weight:400;color:var(--text-subtle)">${escapeHtml(tm.zone)}</div>` : '';
        return `<th>→ ${escapeHtml(t)}${z}</th>`;
      }).join('');
      const bodyRows = sourceAliases.map(src => {
        const sm = nodesMeta.get(src);
        const masterBadge = (sm && sm.is_master) ? ' <span class="meta-tag" style="color:var(--local-text)">主控</span>' : '';
        const zoneBadge = (sm && sm.zone) ? ` <span class="meta-tag">${escapeHtml(sm.zone)}</span>` : '';
        const cells = targets.map(dst => {
          if (src === dst) return '<td style="color:var(--text-subtle)">—</td>';
          const cell = (matrix[src] || {})[dst];
          if (!cell) return '<td style="color:var(--text-subtle)">·</td>';
          const [lbl, cls, canClick] = statusLabels[cell.status] || [escapeHtml(cell.status), 'st-unreachable', true];
          const srcJs = escapeJsAttr(src);
          const dstJs = escapeJsAttr(dst);
          const clickAttr = canClick ? `onclick="provisionSinglePair('${srcJs}', '${dstJs}')"` : '';
          const tip = `${src} → ${dst}\n${cell.detail || ''}${canClick ? '\n(点击自动配置公钥免密与 SSH 别名)' : ''}`;
          return `<td><span class="mesh-pill ${cls}${canClick ? ' clickable' : ''}" data-tip="${escapeHtml(tip)}" ${clickAttr}>${lbl}</span></td>`;
        }).join('');
        return `<tr><td class="mesh-row-head">${escapeHtml(src)}${masterBadge}${zoneBadge}</td>${cells}</tr>`;
      }).join('');
      tableHtml = `
        <div class="mesh-table-wrap">
          <table class="mesh-table">
            <thead><tr><th style="text-align:left;left:0;z-index:3">发起方 \\ 目标机</th>${headCols}</tr></thead>
            <tbody>${bodyRows}</tbody>
          </table>
        </div>
      `;
    }
  }

  pane.innerHTML = `
    <div class="form-section">
      <div class="form-section-title">
        <span>&#128273; 节点间 SSH 免密互通检测与一键授权</span>
        <span style="font-size:11.5px;font-weight:400;color:var(--text-subtle)">当前主控节点：<code>${escapeHtml(masterName)}</code></span>
      </div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
          <select class="f-select" style="width:205px" onchange="meshScope=this.value; renderMeshPane();">
            <option value="master" ${meshScope === 'master' ? 'selected' : ''}>检测范围：主控节点 → 所有服务器</option>
            <option value="same_zone" ${meshScope === 'same_zone' ? 'selected' : ''}>检测范围：同网段内部两两互访</option>
            <option value="all" ${meshScope === 'all' ? 'selected' : ''}>检测范围：全集群 N×N 完整矩阵</option>
          </select>
          <button type="button" class="btn-primary" ${meshLoading ? 'disabled' : ''} onclick="runMeshProbe()">&#128269; 检测免密互通状态</button>
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
          <button type="button" class="btn-secondary" ${meshLoading ? 'disabled' : ''} onclick="provisionMasterToAll()" data-tip="将主控节点的公钥一键写入所有已启用服务器，并在主控 ~/.ssh/config 中配好对应别名">&#9889; 一键打通：主控 → 全部机器</button>
          <button type="button" class="btn-secondary" ${meshLoading ? 'disabled' : ''} onclick="provisionSameZoneAll()" data-tip="让属于同一网段的机器两两之间互相免密（优先使用局域网内网 IP），方便直接 rsync 互传数据">&#9889; 一键打通：同网段两两互访</button>
        </div>
      </div>
      <div style="margin-top:10px">
        <label class="toggle-switch">
          <input type="checkbox" ${meshSyncConfig ? 'checked' : ''} onchange="meshSyncConfig=this.checked">
          <span class="toggle-knob"></span>
          <span class="toggle-label">打通免密时同步在发起方 <code>~/.ssh/config</code> 中维护受管 <code>Host &lt;别名&gt;</code> 配置块（同网段优先填入局域网内网 IP，不破坏原有手写配置）</span>
        </label>
      </div>
    </div>
    ${tableHtml}
  `;
}

async function runMeshProbe() {
  if (hasUnsavedChanges) {
    const saved = await saveAllConfigs(true);
    if (!saved) return;
  }
  meshLoading = true;
  renderMeshPane();
  try {
    const resp = await fetch('/api/ssh-mesh/probe', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({scope: meshScope}),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || '探测失败');
    meshState = data;
  } catch (e) {
    showToast('免密探测失败：' + e.message);
  } finally {
    meshLoading = false;
    renderMeshPane();
  }
}

async function provisionMeshPairs(pairs) {
  if (!pairs || !pairs.length) {
    showToast('没有可打通的目标节点对');
    return;
  }
  if (hasUnsavedChanges) {
    const saved = await saveAllConfigs(true);
    if (!saved) return;
  }
  meshLoading = true;
  renderMeshPane();
  try {
    const resp = await fetch('/api/ssh-mesh/provision', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({pairs, sync_ssh_config: meshSyncConfig}),
    });
    const data = await resp.json().catch(() => ({}));
    const results = data.results || [];
    const okCount = results.filter(r => r.ok).length;
    const failCount = results.length - okCount;
    if (meshState && data.matrix_patch) {
      Object.entries(data.matrix_patch).forEach(([s, row]) => {
        meshState.matrix[s] = Object.assign(meshState.matrix[s] || {}, row);
      });
    } else {
      await runMeshProbe();
      return;
    }
    if (failCount === 0) {
      showToast(`免密配置成功！已打通 ${okCount} 组节点连接`);
    } else {
      const firstErr = results.find(r => !r.ok);
      showToast(`已打通 ${okCount} 组，${failCount} 组未通（${firstErr?.error || firstErr?.detail || '网络不通'}）`);
    }
  } catch (e) {
    showToast('免密配置出错：' + e.message);
  } finally {
    meshLoading = false;
    renderMeshPane();
  }
}

async function provisionSinglePair(src, dst) {
  if (!(await uiConfirm(`确定配置「${src} → ${dst}」的免密登录${meshSyncConfig ? '与 SSH 别名' : ''}吗？`))) return;
  await provisionMeshPairs([{source: src, target: dst}]);
}

async function provisionMasterToAll() {
  const master = agentConfig.master_host || 'localhost';
  const targets = serverConfigs.filter(h => h.enabled !== false && h.alias !== master).map(h => h.alias);
  if (!targets.length) {
    showToast('当前没有已启用的远程目标服务器');
    return;
  }
  if (!(await uiConfirm(`确定将主控节点「${master}」的公钥一键授权给全部 ${targets.length} 台服务器吗？`))) return;
  await provisionMeshPairs(targets.map(t => ({source: master, target: t})));
}

async function provisionSameZoneAll() {
  const active = serverConfigs.filter(h => h.enabled !== false && (h.zone || '').trim() && !h.is_ephemeral);
  const pairs = [];
  for (const a of active) {
    for (const b of active) {
      if (a.alias !== b.alias && a.zone.trim() === b.zone.trim()) {
        pairs.push({source: a.alias, target: b.alias});
      }
    }
  }
  if (!pairs.length) {
    showToast('未找到属于同一固定网段的多台服务器，请先为服务器设置相同的「所属网段」');
    return;
  }
  if (!(await uiConfirm(`确定打通各同网段服务器之间的两两免密访问（共 ${pairs.length} 个方向）吗？`))) return;
  meshScope = 'same_zone';
  await provisionMeshPairs(pairs);
}

// ── Tab 2: Agent Prompt Studio (Presets + Zones + Visual GPU Picker) ──
function getActivePresetObj() {
  const id = agentConfig.active_preset || 'default';
  if (id === 'default') return null;
  return (agentConfig.presets || []).find(p => p.id === id) || null;
}

function isHostEnabledInActivePreset(alias, defaultEnabled) {
  const preset = getActivePresetObj();
  if (preset && Array.isArray(preset.enabled_hosts)) {
    return preset.enabled_hosts.includes(alias);
  }
  return defaultEnabled !== false;
}

function getAllowedGpusInActivePreset(alias, defaultAllowed) {
  const preset = getActivePresetObj();
  if (preset && preset.host_gpus && Object.prototype.hasOwnProperty.call(preset.host_gpus, alias)) {
    return preset.host_gpus[alias];
  }
  return defaultAllowed;
}

function setHostEnabledInActivePreset(alias, enabled) {
  const preset = getActivePresetObj();
  if (preset) {
    if (!Array.isArray(preset.enabled_hosts)) {
      const allCandidates = [];
      if (monitorLocal && agentConfig.local_agent.agent_enabled) allCandidates.push('localhost');
      serverConfigs.forEach(h => { if (h.enabled !== false && h.agent_enabled !== false) allCandidates.push(h.alias); });
      preset.enabled_hosts = allCandidates;
    }
    const set = new Set(preset.enabled_hosts);
    if (enabled) set.add(alias); else set.delete(alias);
    preset.enabled_hosts = [...set];
  } else {
    if (alias === 'localhost') {
      agentConfig.local_agent.agent_enabled = !!enabled;
    } else {
      const h = serverConfigs.find(s => s.alias === alias);
      if (h) h.agent_enabled = !!enabled;
    }
  }
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(120);
}

function setAllowedGpusInActivePreset(alias, allowedArrayOrNull) {
  const preset = getActivePresetObj();
  if (preset) {
    preset.host_gpus = preset.host_gpus || {};
    preset.host_gpus[alias] = allowedArrayOrNull;
  } else {
    if (alias === 'localhost') {
      agentConfig.local_agent.allowed_gpus = allowedArrayOrNull;
    } else {
      const h = serverConfigs.find(s => s.alias === alias);
      if (h) h.allowed_gpus = allowedArrayOrNull;
    }
  }
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(120);
}

function toggleSingleGpuForAgent(alias, gpuIdx, totalCount) {
  const baseHost = alias === 'localhost' ? agentConfig.local_agent : serverConfigs.find(s => s.alias === alias);
  const current = getAllowedGpusInActivePreset(alias, baseHost ? baseHost.allowed_gpus : null);
  let nextSet;
  if (current === null || current === undefined) {
    nextSet = new Set(Array.from({length: totalCount}, (_, i) => i));
  } else {
    nextSet = new Set(current);
  }
  if (nextSet.has(gpuIdx)) nextSet.delete(gpuIdx);
  else nextSet.add(gpuIdx);
  const sorted = [...nextSet].sort((a, b) => a - b);
  // Normalize full selection back to null ("all GPUs allowed")
  if (totalCount > 0 && sorted.length === totalCount) {
    setAllowedGpusInActivePreset(alias, null);
  } else {
    setAllowedGpusInActivePreset(alias, sorted);
  }
}

function parseManualGpuList(alias, text) {
  const trimmed = text.trim();
  if (!trimmed || trimmed.toLowerCase() === 'all') {
    setAllowedGpusInActivePreset(alias, null);
    return;
  }
  const nums = [...new Set(trimmed.split(/[,\s]+/).filter(s => /^\d+$/.test(s)).map(Number))].sort((a, b) => a - b);
  setAllowedGpusInActivePreset(alias, nums);
}

function pickOnlyIdleGpusForHost(alias) {
  const live = (lastData?.hosts || []).find(h => h.alias === alias);
  if (!live || live.status !== 'ok' || !live.gpus?.length) {
    showToast(`${alias} 暂无在线 GPU 实时数据`);
    return;
  }
  const freeIndices = live.gpus.filter(g => _gpuAvailable(g)).map(g => g.index);
  setAllowedGpusInActivePreset(alias, freeIndices);
}

function pickOnlyIdleGpusAll() {
  const liveMap = new Map((lastData?.hosts || []).map(h => [h.alias, h]));
  let updated = 0;
  const targets = [];
  if (monitorLocal && isHostEnabledInActivePreset('localhost', agentConfig.local_agent.agent_enabled)) {
    targets.push('localhost');
  }
  serverConfigs.forEach(h => {
    if (h.enabled !== false && isHostEnabledInActivePreset(h.alias, h.agent_enabled)) {
      targets.push(h.alias);
    }
  });
  targets.forEach(alias => {
    const live = liveMap.get(alias);
    if (live && live.status === 'ok' && live.gpus) {
      const freeIndices = live.gpus.filter(g => _gpuAvailable(g)).map(g => g.index);
      const preset = getActivePresetObj();
      if (preset) {
        preset.host_gpus = preset.host_gpus || {};
        preset.host_gpus[alias] = freeIndices;
      } else if (alias === 'localhost') {
        agentConfig.local_agent.allowed_gpus = freeIndices;
      } else {
        const s = serverConfigs.find(x => x.alias === alias);
        if (s) s.allowed_gpus = freeIndices;
      }
      updated++;
    }
  });
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(80);
  showToast(`已根据实时状态筛选 ${updated} 台在线主机的空闲 GPU`);
}

function resetPresetAllGpus() {
  const preset = getActivePresetObj();
  if (preset) {
    preset.host_gpus = {};
  } else {
    agentConfig.local_agent.allowed_gpus = null;
    serverConfigs.forEach(h => { h.allowed_gpus = null; });
  }
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(80);
}

function selectAgentPreset(id) {
  agentConfig.active_preset = id || 'default';
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(50);
}

async function createAgentPreset() {
  const name = await uiPrompt('请输入新任务预设名称（例如：大模型微调 / 超参搜索）：');
  if (!name || !name.trim()) return;
  const cleanName = name.trim();
  const id = 'preset_' + Date.now();
  const enabledHosts = [];
  if (monitorLocal && isHostEnabledInActivePreset('localhost', agentConfig.local_agent.agent_enabled)) {
    enabledHosts.push('localhost');
  }
  const hostGpus = {};
  serverConfigs.forEach(h => {
    if (h.enabled !== false && isHostEnabledInActivePreset(h.alias, h.agent_enabled)) {
      enabledHosts.push(h.alias);
    }
    const cur = getAllowedGpusInActivePreset(h.alias, h.allowed_gpus);
    if (cur !== null && cur !== undefined) hostGpus[h.alias] = deepClone(cur);
  });
  agentConfig.presets = agentConfig.presets || [];
  agentConfig.presets.push({
    id,
    name: cleanName,
    task_note: '',
    enabled_hosts: enabledHosts,
    host_gpus: hostGpus,
  });
  agentConfig.active_preset = id;
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(50);
}

async function renameAgentPreset() {
  const preset = getActivePresetObj();
  if (!preset) return;
  const name = await uiPrompt('修改任务预设名称：', preset.name);
  if (!name || !name.trim()) return;
  preset.name = name.trim();
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(80);
}

async function deleteAgentPreset() {
  const preset = getActivePresetObj();
  if (!preset) return;
  if (!(await uiConfirm(`确定删除任务预设 "${preset.name}" 吗？`))) return;
  agentConfig.presets = (agentConfig.presets || []).filter(p => p.id !== preset.id);
  agentConfig.active_preset = 'default';
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(50);
}

function addZoneConfig() {
  zonesConfig.push({
    name: '网段' + String.fromCharCode(65 + zonesConfig.length),
    connectivity: 'lan',
    proxy_host: '',
    proxy_port: 7890,
    proxy_url: '',
    note: '',
  });
  agentGlobalExpanded = true;
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(120);
}

function removeZoneConfig(zIdx) {
  zonesConfig.splice(zIdx, 1);
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(120);
}

function getEffectivePromptOptions() {
  const preset = getActivePresetObj();
  if (preset && preset.prompt_options && preset.prompt_options.override_global) {
    return preset.prompt_options;
  }
  agentConfig.prompt_options = agentConfig.prompt_options || {};
  return agentConfig.prompt_options;
}

function togglePresetPromptOverride(checked) {
  const preset = getActivePresetObj();
  if (!preset) return;
  if (checked) {
    preset.prompt_options = Object.assign(deepClone(agentConfig.prompt_options || {}), preset.prompt_options || {}, {override_global: true});
  } else if (preset.prompt_options) {
    preset.prompt_options.override_global = false;
  }
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(80);
}

function applyPromptStylePreset(styleKey) {
  const tpl = (promptStylePresets || {})[styleKey];
  const target = getEffectivePromptOptions();
  target.style = styleKey;
  if (tpl) {
    Object.keys(tpl).forEach(k => {
      if (k !== 'label') target[k] = tpl[k];
    });
  }
  markDirty(true);
  renderAgentStudio();
  schedulePromptPreview(60);
  showToast('已套用提示词风格：' + (tpl ? tpl.label : styleKey));
}

function updatePromptOpt(field, value, reRender = false) {
  const target = getEffectivePromptOptions();
  target[field] = value;
  if (['doc_template', 'rules_text', 'host_template', 'cmd_template'].includes(field)) {
    target.style = 'custom';
  }
  markDirty(true);
  if (reRender) renderAgentStudio();
  schedulePromptPreview(150);
}

function insertTemplateVar(token) {
  const el = lastFocusedTemplateId ? document.getElementById(lastFocusedTemplateId) : null;
  if (el && el.tagName === 'TEXTAREA') {
    const start = el.selectionStart ?? el.value.length;
    const end = el.selectionEnd ?? el.value.length;
    el.value = el.value.slice(0, start) + token + el.value.slice(end);
    el.focus();
    const pos = start + token.length;
    el.setSelectionRange(pos, pos);
    el.dispatchEvent(new Event('input', {bubbles: true}));
    return;
  }
  copyTextSafe(token).then(ok => {
    if (ok) showToast('已复制变量 ' + token + '，可粘贴到下方模板框');
  });
}

function renderVarChips(vars) {
  return `<div class="var-chips">${vars.map(([tok, tip]) =>
    `<button type="button" class="var-chip" data-tip="${escapeHtml(tip)}" onclick="insertTemplateVar('${tok}')">${escapeHtml(tok)}</button>`
  ).join('')}</div>`;
}

function renderAgentStudio() {
  const presetSelect = document.getElementById('agent-preset-select');
  if (presetSelect) {
    const opts = [`<option value="default" ${agentConfig.active_preset === 'default' ? 'selected' : ''}>默认全局配置</option>`];
    (agentConfig.presets || []).forEach(p => {
      opts.push(`<option value="${escapeHtml(p.id)}" ${agentConfig.active_preset === p.id ? 'selected' : ''}>${escapeHtml(p.name)}</option>`);
    });
    presetSelect.innerHTML = opts.join('');
  }
  const activePreset = getActivePresetObj();
  const renameBtn = document.getElementById('btn-rename-preset');
  const deleteBtn = document.getElementById('btn-delete-preset');
  if (renameBtn) renameBtn.style.display = activePreset ? 'inline-block' : 'none';
  if (deleteBtn) deleteBtn.style.display = activePreset ? 'inline-block' : 'none';

  const col = document.getElementById('agent-config-col');
  if (!col) return;

  const allHostOptions = [
    `<option value="localhost" ${agentConfig.master_host === 'localhost' ? 'selected' : ''}>localhost（运行 gnvitop 的本机）</option>`,
    ...serverConfigs.map(h => `<option value="${escapeHtml(h.alias)}" ${agentConfig.master_host === h.alias ? 'selected' : ''}>${escapeHtml(h.alias)}</option>`)
  ].join('');

  const peerHostOptions = serverConfigs.map(h => `<option value="${escapeHtml(h.alias)}">${escapeHtml(h.alias)}</option>`).join('');

  const liveMap = new Map((lastData?.hosts || []).map(h => [h.alias, h]));
  const candidateHosts = [];
  if (monitorLocal) {
    candidateHosts.push({
      alias: 'localhost',
      is_local: true,
      zone: agentConfig.local_agent.zone || '本机',
      is_ephemeral: false,
      expires_at: '',
      agent_enabled: agentConfig.local_agent.agent_enabled,
      allowed_gpus: agentConfig.local_agent.allowed_gpus,
    });
  }
  serverConfigs.filter(h => h.enabled !== false).forEach(h => candidateHosts.push(h));

  const pickerCardsHtml = candidateHosts.map(h => {
    const alias = h.alias;
    const enabled = isHostEnabledInActivePreset(alias, h.agent_enabled);
    const allowed = getAllowedGpusInActivePreset(alias, h.allowed_gpus);
    const live = liveMap.get(alias);
    const gpus = (live && live.status === 'ok' && Array.isArray(live.gpus)) ? live.gpus : [];
    const disk = live?.system?.disk;
    const diskText = disk && disk.total_bytes ? ` · 磁盘空 ${(disk.free_bytes / (1024**3)).toFixed(0)}GB` : '';

    let gpuControlHtml = '';
    if (gpus.length > 0) {
      const pills = gpus.map(g => {
        const isAllowed = allowed === null || allowed === undefined || allowed.includes(g.index);
        const isFree = _gpuAvailable(g);
        const users = (g.processes || []).map(p => p.user).filter(Boolean);
        const subText = isFree
          ? `空闲 ${(g.memory_free_mb / 1024).toFixed(0)}G`
          : (users.length ? `${users[0]} 占` : `已用 ${Math.round(g.memory_usage_pct || 0)}%`);
        const cls = isAllowed ? (`gpu-pill allowed${isFree ? '' : ' busy'}`) : 'gpu-pill forbidden';
        const icon = isAllowed ? '&#10003;' : '&#128274;';
        return `<button type="button" class="${cls}" onclick="toggleSingleGpuForAgent('${escapeJsAttr(alias)}', ${g.index}, ${gpus.length})">
          <span>${icon} GPU ${g.index}</span>
          <span class="gpu-pill-sub">(${escapeHtml(subText)})</span>
        </button>`;
      }).join('');
      gpuControlHtml = `<div class="gpu-pills">${pills}</div>`;
    } else {
      const val = (allowed === null || allowed === undefined) ? '' : allowed.join(',');
      gpuControlHtml = `
        <div style="display:flex;align-items:center;gap:8px;margin-top:8px">
          <span style="font-size:11.5px;color:var(--text-subtle);white-space:nowrap">允许卡号：</span>
          <input class="f-input" style="max-width:220px;padding:4px 8px;font-size:12px" value="${escapeHtml(val)}" placeholder="留空表示全部允许，或如 0,2,3" onchange="parseManualGpuList('${escapeJsAttr(alias)}', this.value)">
          <span style="font-size:11px;color:var(--text-subtle)">${live ? (live.status === 'connecting' ? '正在连接…' : '当前离线，可手填卡号') : ''}</span>
        </div>
      `;
    }

    return `
      <div class="picker-host-card${enabled ? '' : ' host-off'}">
        <div class="picker-host-top">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <label class="toggle-switch">
              <input type="checkbox" ${enabled ? 'checked' : ''} onchange="setHostEnabledInActivePreset('${escapeJsAttr(alias)}', this.checked)">
              <span class="toggle-knob"></span>
              <span style="font-weight:700;color:var(--text-strong)">${escapeHtml(alias)}</span>
            </label>
            ${h.zone ? `<span class="meta-tag">${escapeHtml(h.zone)}</span>` : ''}
            ${h.is_ephemeral ? `<span class="meta-tag ephemeral-ok">临时租用</span>` : ''}
            <span style="font-size:11.5px;color:var(--text-subtle)">${gpus.length ? `${gpus.length}x ${escapeHtml(gpus[0].name)}` : ''}${escapeHtml(diskText)}</span>
          </div>
          <div style="display:flex;gap:6px">
            ${gpus.length ? `<button class="btn-tiny" onclick="pickOnlyIdleGpusForHost('${escapeJsAttr(alias)}')">仅勾空闲</button>` : ''}
            <button class="btn-tiny" onclick="setAllowedGpusInActivePreset('${escapeJsAttr(alias)}', null)">全选</button>
            ${!h.is_local ? `<button class="btn-tiny" onclick="openServerEditor('${escapeJsAttr(alias)}')">配置详情</button>` : ''}
          </div>
        </div>
        ${enabled ? gpuControlHtml : ''}
      </div>
    `;
  }).join('');

  const pOpts = getEffectivePromptOptions();
  const presetOverriding = !!(activePreset && activePreset.prompt_options && activePreset.prompt_options.override_global);
  const hostVarsList = [
    ['{{alias}}', '服务器别名'],
    ['{{zone_and_type}}', '所属网段与临时机标记'],
    ['{{gpu_spec}}', 'GPU 型号与数量规格'],
    ['{{allowed_gpus}}', '允许使用的卡号列表'],
    ['{{forbidden_gpus}}', '禁止使用的卡号列表'],
    ['{{ssh_line}}', '整行：SSH 连接与内网 IP（受开关控制）'],
    ['{{gpus_line}}', '整行：可用显卡说明（受开关控制）'],
    ['{{env_line}}', '整行：Python 与工作目录（未填或关闭时自动隐藏）'],
    ['{{disk_line}}', '整行：磁盘剩余空间（受开关控制）'],
    ['{{proxy_line}}', '整行：外网与代理借道说明（受开关控制）'],
    ['{{ephemeral_line}}', '整行：临时机到期提醒'],
    ['{{note_line}}', '整行：单机备注'],
    ['{{cmd_block}}', '整块：启动参考命令（开启启动命令时生效）'],
    ['{{hostname}}', '连接地址 HostName'],
    ['{{lan_ip}}', '同网段内网 IP'],
    ['{{tailscale_ip}}', 'Tailscale 地址/IP（含自动识别）'],
    ['{{proxy_url}}', '解析后的 HTTP 代理 URL'],
    ['{{python_env}}', 'Python 环境路径'],
    ['{{workdir}}', '工作目录'],
  ];
  const docVarsList = [
    ['{{preset_name}}', '当前方案名称'],
    ['{{export_time}}', '导出时间'],
    ['{{master_info}}', '主控节点与所属网段'],
    ['{{task_note_section}}', '预设专项要求段落'],
    ['{{rules_section}}', '使用说明/规则段落'],
    ['{{topology_section}}', '网络拓扑与传输规则段落'],
    ['{{host_count}}', '可用机器台数'],
    ['{{hosts_section}}', '所有可用机器渲染汇总结果'],
  ];

  col.innerHTML = `
    ${activePreset ? `
      <div class="form-section" style="padding:12px 14px">
        <div class="field">
          <label>当前任务预设「${escapeHtml(activePreset.name)}」专项要求（选填，将置顶写入提示词）</label>
          <textarea class="f-textarea" style="min-height:52px" placeholder="例如：本批实验是 7B LoRA 微调，单实验仅需 1 张 >=24GB 的卡，跑完将 adapter 推至 ModelScope…" oninput="updateActivePresetNote(this.value)">${escapeHtml(activePreset.task_note || '')}</textarea>
        </div>
      </div>
    ` : ''}

    <div class="form-section" style="padding:12px 14px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
        <span style="font-size:12px;font-weight:700;color:var(--text-strong)">&#9998; 提示词内容裁剪与自定义模板</span>
        <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
          <button type="button" class="btn-tiny" style="${pOpts.style==='minimal'?'border-color:var(--accent);color:var(--local-text);font-weight:600':''}" onclick="applyPromptStylePreset('minimal')">极简清单</button>
          <button type="button" class="btn-tiny" style="${pOpts.style==='standard'?'border-color:var(--accent);color:var(--local-text);font-weight:600':''}" onclick="applyPromptStylePreset('standard')">标准清爽</button>
          <button type="button" class="btn-tiny" style="${pOpts.style==='strict'?'border-color:var(--accent);color:var(--local-text);font-weight:600':''}" onclick="applyPromptStylePreset('strict')">严格指令</button>
          <button type="button" class="btn-tiny" style="color:var(--local-text)" onclick="agentTemplateExpanded=!agentTemplateExpanded; renderAgentStudio();">
            ${agentTemplateExpanded ? '收起模板编辑 ▲' : '编辑文字模板 ▼'}
          </button>
        </div>
      </div>

      <div class="quick-toggles-grid">
        <label class="toggle-switch">
          <input type="checkbox" ${pOpts.show_rules !== false ? 'checked' : ''} onchange="updatePromptOpt('show_rules', this.checked, agentTemplateExpanded)">
          <span class="toggle-knob"></span>
          <span class="toggle-label">使用说明/规则</span>
        </label>
        <label class="toggle-switch">
          <input type="checkbox" ${pOpts.show_topology !== false ? 'checked' : ''} onchange="updatePromptOpt('show_topology', this.checked)">
          <span class="toggle-knob"></span>
          <span class="toggle-label">网络拓扑与传输</span>
        </label>
        <label class="toggle-switch" data-tip="开启时，仅当某台机器填写了 Python 路径或工作目录才会输出；关闭则一律不写环境与目录">
          <input type="checkbox" ${pOpts.show_env !== false ? 'checked' : ''} onchange="updatePromptOpt('show_env', this.checked)">
          <span class="toggle-knob"></span>
          <span class="toggle-label">环境与工作目录</span>
        </label>
        <label class="toggle-switch">
          <input type="checkbox" ${pOpts.show_disk !== false ? 'checked' : ''} onchange="updatePromptOpt('show_disk', this.checked)">
          <span class="toggle-knob"></span>
          <span class="toggle-label">磁盘剩余空间</span>
        </label>
        <label class="toggle-switch">
          <input type="checkbox" ${pOpts.show_proxy !== false ? 'checked' : ''} onchange="updatePromptOpt('show_proxy', this.checked, true)">
          <span class="toggle-knob"></span>
          <span class="toggle-label">外网与代理说明</span>
        </label>
        ${pOpts.show_proxy !== false ? `
          <label class="toggle-switch" data-tip="勾选后，直连不限速的机器不显示外网说明，只对需要借道挂代理的机器输出提醒">
            <input type="checkbox" ${pOpts.proxy_only_when_needed ? 'checked' : ''} onchange="updatePromptOpt('proxy_only_when_needed', this.checked)">
            <span class="toggle-knob"></span>
            <span class="toggle-label">仅需挂代理时显示</span>
          </label>
        ` : ''}
        <label class="toggle-switch">
          <input type="checkbox" ${pOpts.show_forbidden_gpus !== false ? 'checked' : ''} onchange="updatePromptOpt('show_forbidden_gpus', this.checked)">
          <span class="toggle-knob"></span>
          <span class="toggle-label">标注禁用卡号</span>
        </label>
        <label class="toggle-switch" data-tip="是否在每台机器下附带含 CUDA_VISIBLE_DEVICES / nohup 的 bash 启动参考代码块">
          <input type="checkbox" ${pOpts.show_cmd_template ? 'checked' : ''} onchange="updatePromptOpt('show_cmd_template', this.checked, agentTemplateExpanded)">
          <span class="toggle-knob"></span>
          <span class="toggle-label">附带启动命令块 (CUDA_VISIBLE_DEVICES 等)</span>
        </label>
      </div>

      ${agentTemplateExpanded ? `
        <div style="border-top:1px solid var(--border);margin-top:12px;padding-top:12px;display:grid;gap:12px">
          ${activePreset ? `
            <label class="toggle-switch">
              <input type="checkbox" ${presetOverriding ? 'checked' : ''} onchange="togglePresetPromptOverride(this.checked)">
              <span class="toggle-knob"></span>
              <span class="toggle-label">为当前任务预设「${escapeHtml(activePreset.name)}」独立保存一套显示项与文字模板（不勾选则所有预设共用全局模板）</span>
            </label>
          ` : ''}

          ${pOpts.show_rules !== false ? `
            <div class="field">
              <label>使用说明 / 全局规则正文（可自由删改措辞；<code>{{notify_line}}</code> 会在启用通知联动时自动替换为通知说明）</label>
              <textarea class="f-textarea" id="tpl-rules" style="min-height:84px;font-family:ui-monospace,monospace;font-size:12px" onfocus="lastFocusedTemplateId='tpl-rules'" oninput="updatePromptOpt('rules_text', this.value)">${escapeHtml(pOpts.rules_text ?? '')}</textarea>
            </div>
          ` : ''}

          <div class="field">
            <label>单台服务器条目模板（未启用或留空的 <code>{{..._line}}</code> 占位行会自动移除，不留空行；点击下方蓝色标签可插入光标处）</label>
            ${renderVarChips(hostVarsList)}
            <textarea class="f-textarea" id="tpl-host" style="min-height:125px;font-family:ui-monospace,monospace;font-size:12px" onfocus="lastFocusedTemplateId='tpl-host'" oninput="updatePromptOpt('host_template', this.value)">${escapeHtml(pOpts.host_template ?? '')}</textarea>
          </div>

          ${pOpts.show_cmd_template ? `
            <div class="field">
              <label>启动命令代码块模板（仅开启「附带启动命令块」时渲染）</label>
              ${renderVarChips([
                ['{{proxy_export_line}}', '需要代理时自动生成 export HTTP_PROXY=...'],
                ['{{workdir_cd_line}}', '填了工作目录时生成 mkdir && cd'],
                ['{{device_env_prefix}}', 'CUDA_VISIBLE_DEVICES=... 前缀'],
                ['{{device_var}}', 'CUDA_VISIBLE_DEVICES 或 MACA_VISIBLE_DEVICES'],
                ['{{allowed_gpus}}', '允许卡号列表'],
                ['{{python_or_default}}', '填写的 Python 路径（未填为 python3）'],
              ])}
              <textarea class="f-textarea" id="tpl-cmd" style="min-height:76px;font-family:ui-monospace,monospace;font-size:12px" onfocus="lastFocusedTemplateId='tpl-cmd'" oninput="updatePromptOpt('cmd_template', this.value)">${escapeHtml(pOpts.cmd_template ?? '')}</textarea>
            </div>
          ` : ''}

          <div class="field">
            <label>全局文档总骨架模板</label>
            ${renderVarChips(docVarsList)}
            <textarea class="f-textarea" id="tpl-doc" style="min-height:110px;font-family:ui-monospace,monospace;font-size:12px" onfocus="lastFocusedTemplateId='tpl-doc'" oninput="updatePromptOpt('doc_template', this.value)">${escapeHtml(pOpts.doc_template ?? '')}</textarea>
          </div>
        </div>
      ` : ''}
    </div>

    <div class="form-section" style="padding:12px 14px">
      <div class="form-section-title" style="margin-bottom:${agentGlobalExpanded ? '12px' : '0'};cursor:pointer" onclick="agentGlobalExpanded=!agentGlobalExpanded; renderAgentStudio();">
        <span>&#127760; 集群全局拓扑、主控节点与 ModelScope 传输规则</span>
        <span style="font-size:12px;color:var(--local-text)">${agentGlobalExpanded ? '收起 ▲' : '展开编辑 ▼'}</span>
      </div>
      ${agentGlobalExpanded ? `
        <div class="form-grid" style="margin-top:8px">
          <div class="field">
            <label>Agent 所在主控节点</label>
            <select class="f-select" onchange="agentConfig.master_host=this.value; markDirty(true); schedulePromptPreview(100);">
              ${allHostOptions}
            </select>
          </div>
          <div class="field">
            <label>主控所属网段（若主控为 localhost 可手填）</label>
            <input class="f-input" list="zones-datalist" value="${escapeHtml(agentConfig.master_zone || '')}" placeholder="例如：网段A" oninput="agentConfig.master_zone=this.value; markDirty(true); schedulePromptPreview(200);">
          </div>
          <div class="field">
            <label>ModelScope 仓库前缀 / 中转地址</label>
            <input class="f-input" value="${escapeHtml(agentConfig.modelscope_repo || '')}" placeholder="例如：your-org/exp-checkpoints" oninput="agentConfig.modelscope_repo=this.value; markDirty(true); schedulePromptPreview(200);">
          </div>
          <div class="field">
            <label>本地自动同步提示词文件路径</label>
            <div style="display:flex;gap:8px;align-items:center">
              <label class="toggle-switch" data-tip="每次点击保存时自动把最新 Markdown 覆写到该路径">
                <input type="checkbox" ${agentConfig.auto_export_enabled !== false ? 'checked' : ''} onchange="agentConfig.auto_export_enabled=this.checked; markDirty(true);">
                <span class="toggle-knob"></span>
              </label>
              <input class="f-input" value="${escapeHtml(agentConfig.auto_export_path || '')}" placeholder="~/.gnvitop/CLUSTER_PROMPT.md" oninput="agentConfig.auto_export_path=this.value; markDirty(true);">
            </div>
          </div>

          <div class="field full">
            <div style="display:flex;justify-content:space-between;align-items:center">
              <label>网段定义与互联关系（清晰告知 Agent 哪些走内网、哪些走 Tailscale、哪台做同网段代理）</label>
              <button type="button" class="btn-tiny" onclick="addZoneConfig()">+ 添加网段</button>
            </div>
            <div class="zone-table">
              ${(zonesConfig || []).map((z, zi) => `
                <div class="zone-row">
                  <input class="f-input" value="${escapeHtml(z.name)}" placeholder="网段名(如网段B)" oninput="zonesConfig[${zi}].name=this.value; markDirty(true); schedulePromptPreview(200);">
                  <select class="f-select" onchange="zonesConfig[${zi}].connectivity=this.value; markDirty(true); schedulePromptPreview(120);">
                    <option value="lan" ${z.connectivity === 'lan' ? 'selected' : ''}>与主控同局域网直连</option>
                    <option value="tailscale" ${z.connectivity === 'tailscale' ? 'selected' : ''}>仅 Tailscale 互联</option>
                    <option value="public" ${z.connectivity === 'public' ? 'selected' : ''}>公网 SSH</option>
                  </select>
                  <select class="f-select" onchange="zonesConfig[${zi}].proxy_host=this.value; markDirty(true); schedulePromptPreview(120);">
                    <option value="">无网段默认代理机</option>
                    ${serverConfigs.map(h => `<option value="${escapeHtml(h.alias)}" ${z.proxy_host === h.alias ? 'selected' : ''}>代理机: ${escapeHtml(h.alias)}</option>`).join('')}
                  </select>
                  <input class="f-input" type="number" value="${escapeHtml(z.proxy_port || 7890)}" placeholder="端口" oninput="zonesConfig[${zi}].proxy_port=parseInt(this.value||7890,10); markDirty(true); schedulePromptPreview(200);">
                  <input class="f-input" value="${escapeHtml(z.note || '')}" placeholder="备注说明" oninput="zonesConfig[${zi}].note=this.value; markDirty(true); schedulePromptPreview(200);">
                  <button type="button" class="btn-tiny btn-danger" onclick="removeZoneConfig(${zi})">&times;</button>
                </div>
              `).join('')}
            </div>
          </div>

          <div class="field full">
            <label>跨网段与大数据传输说明</label>
            <textarea class="f-textarea" oninput="agentConfig.transfer_note=this.value; markDirty(true); schedulePromptPreview(250);">${escapeHtml(agentConfig.transfer_note || '')}</textarea>
          </div>
          <div class="field full">
            <label>其他全局补充铁律（选填）</label>
            <textarea class="f-textarea" style="min-height:48px" placeholder="例如：统一使用 swanlab / wandb 记录实验；所有训练开启 bf16…" oninput="agentConfig.extra_rules=this.value; markDirty(true); schedulePromptPreview(250);">${escapeHtml(agentConfig.extra_rules || '')}</textarea>
          </div>
          <div class="field full">
            <label class="toggle-switch">
              <input type="checkbox" ${agentConfig.include_notify_cmd !== false ? 'checked' : ''} onchange="agentConfig.include_notify_cmd=this.checked; markDirty(true); schedulePromptPreview(100);">
              <span class="toggle-knob"></span>
              <span class="toggle-label">当已启用 Webhook / ntfy 时，在提示词中指示 Agent 在训练完成或异常时执行 <code>gnvitop --notify</code> 通知我</span>
            </label>
          </div>
        </div>
      ` : ''}
    </div>

    <div style="font-size:12.5px;font-weight:700;color:var(--text-strong);margin:10px 0 8px">
      点选允许 Agent 调度的机器与显卡（点击单张卡可切换 允许 / 禁用）：
    </div>
    ${pickerCardsHtml || '<div style="color:var(--text-subtle);font-size:13px">暂无可用机器，请先在「服务器管理」中添加。</div>'}
  `;
}

function updateActivePresetNote(val) {
  const p = getActivePresetObj();
  if (!p) return;
  p.task_note = val;
  markDirty(true);
  schedulePromptPreview(220);
}

function schedulePromptPreview(delay = 180) {
  clearTimeout(promptPreviewTimer);
  promptPreviewTimer = setTimeout(fetchPromptPreview, delay);
}

async function fetchPromptPreview() {
  const previewEl = document.getElementById('agent-prompt-preview');
  try {
    const resp = await fetch('/api/agent/prompt/preview', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        hosts: serverConfigs.map(serializeHostForSave),
        monitor_local: monitorLocal,
        local_disk_path: localDiskPath,
        metrics: metricSettings,
        zones: zonesConfig,
        agent_config: agentConfig,
        webhook_config: serializeWebhookForSave(),
        preset: agentConfig.active_preset,
      }),
    });
    const data = await resp.json();
    if (data.markdown != null) {
      lastRenderedPrompt = data.markdown;
      if (previewEl) previewEl.textContent = data.markdown;
    }
  } catch (e) {
    if (previewEl) previewEl.textContent = '预览生成失败：' + e.message;
  }
}

async function copyAgentPrompt() {
  if (!lastRenderedPrompt) await fetchPromptPreview();
  const ok = await copyTextSafe(lastRenderedPrompt);
  if (ok) {
    showToast('提示词已复制到剪贴板！可直接粘贴给 Agent');
  } else {
    showToast('复制失败，请手动在右侧预览框全选复制');
  }
}

async function downloadAgentPrompt() {
  if (!lastRenderedPrompt) await fetchPromptPreview();
  const blob = new Blob([lastRenderedPrompt], {type: 'text/markdown;charset=utf-8'});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  const preset = getActivePresetObj();
  const suffix = preset ? `-${preset.name}` : '';
  a.href = url;
  a.download = `CLUSTER_PROMPT${suffix}.md`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  showToast('已下载提示词 Markdown 文件');
}

async function saveAndExportPromptNow() {
  const saved = await saveAllConfigs(true);
  if (!saved) return;
  try {
    const resp = await fetch('/api/agent/prompt/export', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({preset: agentConfig.active_preset, path: agentConfig.auto_export_path}),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || '写入文件失败');
    showToast('已保存配置并导出提示词至：' + data.path);
  } catch (e) {
    showToast('导出失败：' + e.message);
  }
}

// ── Tab 3: Webhook / ntfy Notification Settings ──
function renderNotifyPane() {
  const pane = document.getElementById('notify-pane-content');
  if (!pane) return;
  const wh = webhookConfig;
  const ev = wh.events || {};
  const isNtfy = (wh.provider || 'ntfy') === 'ntfy';

  pane.innerHTML = `
    <div class="form-section">
      <div class="form-section-title">
        <span>1. 服务端 Webhook / ntfy 实时推送（关闭浏览器依然 24 小时生效）</span>
        <label class="toggle-switch">
          <input type="checkbox" ${wh.enabled ? 'checked' : ''} onchange="webhookConfig.enabled=this.checked; markDirty(true); renderNotifyPane();">
          <span class="toggle-knob"></span>
          <span class="toggle-label">启用推送</span>
        </label>
      </div>

      <div class="form-grid">
        <div class="field full">
          <label>推送通道类型</label>
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button type="button" class="${isNtfy ? 'btn-primary' : 'btn-secondary'}" onclick="webhookConfig.provider='ntfy'; markDirty(true); renderNotifyPane();">ntfy 推送（官方或自建服务）</button>
            <button type="button" class="${!isNtfy ? 'btn-primary' : 'btn-secondary'}" onclick="webhookConfig.provider='webhook'; markDirty(true); renderNotifyPane();">通用 Webhook (飞书/钉钉/Bark/自定义 JSON)</button>
          </div>
        </div>

        ${isNtfy ? `
          <div class="field">
            <label>ntfy 服务地址 (Server URL)</label>
            <input class="f-input" value="${escapeHtml(wh.ntfy_server || 'https://ntfy.sh')}" placeholder="https://ntfy.yourdomain.com" oninput="webhookConfig.ntfy_server=this.value; markDirty(true);">
          </div>
          <div class="field">
            <label>Topic 主题名</label>
            <input class="f-input" value="${escapeHtml(wh.ntfy_topic || '')}" placeholder="例如：my-gpu-cluster" oninput="webhookConfig.ntfy_topic=this.value; markDirty(true);">
          </div>
          <div class="field">
            <label>鉴权方式</label>
            <select class="f-select" onchange="webhookConfig.ntfy_auth_type=this.value; markDirty(true); renderNotifyPane();">
              <option value="none" ${wh.ntfy_auth_type === 'none' ? 'selected' : ''}>无需鉴权（公开或内网私有实例）</option>
              <option value="token" ${wh.ntfy_auth_type === 'token' ? 'selected' : ''}>Access Token (Bearer tk_...)</option>
              <option value="basic" ${wh.ntfy_auth_type === 'basic' ? 'selected' : ''}>用户名 + 密码 (Basic Auth)</option>
            </select>
          </div>
          <div class="field">
            <label>默认优先级与图标标签 (Tags)</label>
            <div style="display:flex;gap:8px">
              <select class="f-select" style="width:125px" onchange="webhookConfig.ntfy_priority=parseInt(this.value,10); markDirty(true);">
                ${[1,2,3,4,5].map(p => `<option value="${p}" ${(wh.ntfy_priority || 3) === p ? 'selected' : ''}>优先级 ${p}${p===3?' (标准)':p===5?' (紧急)':''}</option>`).join('')}
              </select>
              <input class="f-input" value="${escapeHtml(wh.ntfy_tags ?? 'computer,bell')}" placeholder="computer,bell" oninput="webhookConfig.ntfy_tags=this.value; markDirty(true);">
            </div>
          </div>
          ${wh.ntfy_auth_type === 'token' ? `
            <div class="field full">
              <label>ntfy Access Token ${wh.has_ntfy_token ? '（已加密保存，不改请留空）' : ''}</label>
              <input class="f-input" type="password" value="${escapeHtml(wh.ntfy_token || '')}" placeholder="${wh.has_ntfy_token ? '留空保留已存 Token' : 'tk_...'}" oninput="webhookConfig.ntfy_token=this.value; markDirty(true);">
            </div>
          ` : ''}
          ${wh.ntfy_auth_type === 'basic' ? `
            <div class="field">
              <label>ntfy 用户名</label>
              <input class="f-input" value="${escapeHtml(wh.ntfy_username || '')}" oninput="webhookConfig.ntfy_username=this.value; markDirty(true);">
            </div>
            <div class="field">
              <label>ntfy 密码 ${wh.has_ntfy_password ? '（已加密保存，不改请留空）' : ''}</label>
              <input class="f-input" type="password" value="${escapeHtml(wh.ntfy_password || '')}" placeholder="${wh.has_ntfy_password ? '留空保留原密码' : '密码'}" oninput="webhookConfig.ntfy_password=this.value; markDirty(true);">
            </div>
          ` : ''}
        ` : `
          <div class="field full">
            <label>Webhook POST URL</label>
            <input class="f-input" value="${escapeHtml(wh.webhook_url || '')}" placeholder="https://open.feishu.cn/open-apis/bot/v2/hook/..." oninput="webhookConfig.webhook_url=this.value; markDirty(true);">
          </div>
          <div class="field full">
            <label>自定义 JSON Body 模板（选填，留空发送通用 JSON；支持变量 <code>{{title}}</code> <code>{{message}}</code> <code>{{host}}</code> <code>{{event}}</code> <code>{{time}}</code>）</label>
            <textarea class="f-textarea" placeholder='例如飞书机器人：{"msg_type":"text","content":{"text":"{{title}}\\n{{message}}"}}' oninput="webhookConfig.webhook_template=this.value; markDirty(true);">${escapeHtml(wh.webhook_template || '')}</textarea>
          </div>
        `}

        <div class="field full" style="padding-top:4px">
          <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
            <button type="button" class="btn-secondary" id="btn-test-webhook" onclick="sendTestWebhook()">&#128640; 发送测试通知</button>
            <span class="field-hint">提示：保存配置后，Agent 或脚本可随时在终端运行 <code>gnvitop --notify "训练完成" "实验结果摘要"</code> 直接推送到你的手机。</span>
          </div>
          <div class="test-banner" id="webhook-test-banner" style="margin-top:10px;margin-bottom:0"></div>
        </div>
      </div>
    </div>

    <div class="form-section">
      <div class="form-section-title"><span>2. 自动监控触发规则与防刷屏设置</span></div>
      <div class="form-grid">
        <div class="field">
          <label>连续确认采样次数（防瞬时抖动误报）</label>
          <input class="f-input" type="number" min="1" max="10" value="${escapeHtml(wh.confirm_samples || 2)}" oninput="webhookConfig.confirm_samples=parseInt(this.value||2,10); markDirty(true);">
        </div>
        <div class="field">
          <label>同类告警冷却时间（分钟）</label>
          <input class="f-input" type="number" min="0" max="1440" value="${escapeHtml(wh.cooldown_minutes ?? 30)}" oninput="webhookConfig.cooldown_minutes=parseFloat(this.value||0); markDirty(true);">
        </div>

        <div class="field full" style="display:grid;gap:10px;margin-top:4px">
          <label class="toggle-switch">
            <input type="checkbox" ${ev.gpu_idle !== false ? 'checked' : ''} onchange="webhookConfig.events.gpu_idle=this.checked; markDirty(true);">
            <span class="toggle-knob"></span>
            <span class="toggle-label">GPU 空闲释放通知（当显卡从占用变为连续空闲时推送）</span>
          </label>
          <div style="padding-left:40px;display:flex;gap:18px;flex-wrap:wrap">
            <label class="toggle-switch">
              <input type="checkbox" ${ev.gpu_idle_allowed_only !== false ? 'checked' : ''} onchange="webhookConfig.events.gpu_idle_allowed_only=this.checked; markDirty(true);">
              <span class="toggle-knob"></span>
              <span class="toggle-label">仅关注允许使用的白名单显卡</span>
            </label>
            <label class="toggle-switch">
              <input type="checkbox" ${ev.gpu_idle_watched_only ? 'checked' : ''} onchange="webhookConfig.events.gpu_idle_watched_only=this.checked; markDirty(true);">
              <span class="toggle-knob"></span>
              <span class="toggle-label">仅关注看板上点亮铃铛 &#128276; 的服务器</span>
            </label>
          </div>

          <label class="toggle-switch">
            <input type="checkbox" ${ev.host_offline !== false ? 'checked' : ''} onchange="webhookConfig.events.host_offline=this.checked; markDirty(true);">
            <span class="toggle-knob"></span>
            <span class="toggle-label">服务器离线告警（SSH 探测连续失败时推送）</span>
          </label>
          <label class="toggle-switch">
            <input type="checkbox" ${ev.host_recover !== false ? 'checked' : ''} onchange="webhookConfig.events.host_recover=this.checked; markDirty(true);">
            <span class="toggle-knob"></span>
            <span class="toggle-label">服务器恢复上线通知</span>
          </label>

          <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
            <label class="toggle-switch">
              <input type="checkbox" ${ev.disk_low !== false ? 'checked' : ''} onchange="webhookConfig.events.disk_low=this.checked; markDirty(true);">
              <span class="toggle-knob"></span>
              <span class="toggle-label">监控目录磁盘空间不足预警，阈值低于 (GB)：</span>
            </label>
            <input class="f-input" style="width:90px" type="number" min="1" value="${escapeHtml(ev.disk_low_gb ?? 20)}" oninput="webhookConfig.events.disk_low_gb=parseFloat(this.value||20); markDirty(true);">
          </div>

          <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
            <label class="toggle-switch">
              <input type="checkbox" ${ev.gpu_overheat ? 'checked' : ''} onchange="webhookConfig.events.gpu_overheat=this.checked; markDirty(true);">
              <span class="toggle-knob"></span>
              <span class="toggle-label">GPU 高温预警，温度达到 (°C)：</span>
            </label>
            <input class="f-input" style="width:90px" type="number" min="50" max="110" value="${escapeHtml(ev.gpu_overheat_c ?? 85)}" oninput="webhookConfig.events.gpu_overheat_c=parseFloat(this.value||85); markDirty(true);">
          </div>

          <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
            <label class="toggle-switch">
              <input type="checkbox" ${ev.ephemeral_expiring !== false ? 'checked' : ''} onchange="webhookConfig.events.ephemeral_expiring=this.checked; markDirty(true);">
              <span class="toggle-knob"></span>
              <span class="toggle-label">临时租用服务器到期预警，提前提醒小时数：</span>
            </label>
            <input class="f-input" style="width:90px" type="number" step="0.5" min="0.5" value="${escapeHtml(ev.ephemeral_warn_hours ?? 2)}" oninput="webhookConfig.events.ephemeral_warn_hours=parseFloat(this.value||2); markDirty(true);">
          </div>

          <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
            <label class="toggle-switch">
              <input type="checkbox" ${ev.gpu_hang !== false ? 'checked' : ''} onchange="webhookConfig.events.gpu_hang=this.checked; markDirty(true);">
              <span class="toggle-knob"></span>
              <span class="toggle-label">训练进程疑似卡死预警（显存占用 &ge; 1GB 但连续 0% 利用率达到分钟数）：</span>
            </label>
            <input class="f-input" style="width:90px" type="number" min="1" max="720" value="${escapeHtml(ev.gpu_hang_minutes ?? 20)}" oninput="webhookConfig.events.gpu_hang_minutes=parseFloat(this.value||20); markDirty(true);">
          </div>
        </div>
      </div>
    </div>

    <div class="form-section">
      <div class="form-section-title"><span>3. 浏览器本地桌面弹窗通知</span></div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap">
        <label class="toggle-switch">
          <input type="checkbox" ${notifyEnabled ? 'checked' : ''} onchange="setNotifyEnabled(this.checked); renderNotifyPane();">
          <span class="toggle-knob"></span>
          <span class="toggle-label">开启网页端桌面通知（开启后卡片右上角显示 &#128276; 关注按钮）</span>
        </label>
        <button type="button" class="btn-secondary" onclick="toggleGlobalWatch()">切换关注全部主机</button>
      </div>
    </div>
  `;
}

async function sendTestWebhook() {
  const btn = document.getElementById('btn-test-webhook');
  const banner = document.getElementById('webhook-test-banner');
  if (btn) { btn.disabled = true; btn.textContent = '发送中…'; }
  if (banner) { banner.className = 'test-banner show'; banner.textContent = '正在向目标地址发送测试通知…'; }
  try {
    const resp = await fetch('/api/notify/test', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({webhook_config: serializeWebhookForSave()}),
    });
    const data = await resp.json().catch(() => ({}));
    if (data.ok) {
      if (banner) { banner.className = 'test-banner show ok'; banner.textContent = '测试通知发送成功！请查看你的 ntfy 客户端或 Webhook 接收端（' + data.detail + '）'; }
    } else {
      if (banner) { banner.className = 'test-banner show fail'; banner.textContent = '发送失败：' + (data.detail || data.error || '未知错误'); }
    }
  } catch (e) {
    if (banner) { banner.className = 'test-banner show fail'; banner.textContent = '请求异常：' + e.message; }
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = '&#128640; 发送测试通知'; }
  }
}

// ── Tab 4: General Display & Backup ──
function renderGeneralPane() {
  const pane = document.getElementById('general-pane-content');
  if (!pane) return;
  pane.innerHTML = `
    <div class="form-section">
      <div class="form-section-title"><span>1. 界面显示与自动刷新</span></div>
      <div class="form-grid">
        <div class="field">
          <label>界面主题</label>
          <div class="theme-toggle" style="width:fit-content">
            <button class="${currentTheme === 'dark' ? 'active' : ''}" onclick="setTheme('dark')">深色模式</button>
            <button class="${currentTheme === 'light' ? 'active' : ''}" onclick="setTheme('light')">浅色模式</button>
          </div>
        </div>
        <div class="field">
          <label>默认卡片视图</label>
          <div class="mode-toggle" style="width:fit-content">
            <button class="${currentMode === 'normal' ? 'active' : ''}" onclick="setMode('normal')">完整展开</button>
            <button class="${currentMode === 'compact' ? 'active' : ''}" onclick="setMode('compact')">紧凑卡片</button>
          </div>
        </div>
        <div class="field">
          <label>自动刷新</label>
          <div style="padding-top:6px">
            <label class="toggle-switch">
              <input type="checkbox" ${autoRefreshEnabled ? 'checked' : ''} onchange="setAutoRefreshEnabled(this.checked)">
              <span class="toggle-knob"></span>
              <span class="toggle-label">按间隔自动拉取最新监控数据</span>
            </label>
          </div>
        </div>
        <div class="field">
          <label>自动刷新间隔</label>
          <select class="f-select" onchange="setInterval_(this.value)">
            ${[[5,'5 秒'],[10,'10 秒'],[30,'30 秒'],[300,'5 分钟']].map(([v, label]) => `
              <option value="${v}" ${refreshIntervalSecs === v ? 'selected' : ''}>${label}</option>
            `).join('')}
          </select>
        </div>
        <div class="field full">
          <label>服务启动行为（适用于托盘外壳托管 / 常驻后台）</label>
          <div style="padding-top:4px">
            <label class="toggle-switch">
              <input type="checkbox" ${openBrowserOnStart ? 'checked' : ''} onchange="openBrowserOnStart=this.checked; markDirty(true);">
              <span class="toggle-knob"></span>
              <span class="toggle-label">启动 gnvitop 时自动弹出系统浏览器（通过托盘后台无终端启动时已默认自动静默，也可在此彻底关闭）</span>
            </label>
          </div>
        </div>
      </div>
    </div>

    <div class="form-section">
      <div class="form-section-title"><span>2. 本机监控与新服务器默认采集项</span></div>
      <div class="form-grid">
        <div class="field">
          <label>监控运行 gnvitop 的本机 (localhost)</label>
          <div style="padding-top:6px">
            <label class="toggle-switch">
              <input type="checkbox" ${monitorLocal ? 'checked' : ''} onchange="monitorLocal=this.checked; markDirty(true);">
              <span class="toggle-knob"></span>
              <span class="toggle-label">将本机加入看板</span>
            </label>
          </div>
        </div>
        <div class="field">
          <label>本机磁盘监控路径</label>
          <input class="f-input" value="${escapeHtml(localDiskPath || '~')}" placeholder="~, /, /data" oninput="localDiskPath=this.value; markDirty(true);">
        </div>
        <div class="field">
          <label>本机局域网内网 IP（选填）</label>
          <input class="f-input" value="${escapeHtml(agentConfig.local_agent?.lan_ip || '')}" placeholder="例如：192.168.1.10" oninput="agentConfig.local_agent.lan_ip=this.value.trim(); markDirty(true);">
        </div>
        <div class="field">
          <label>本机 Tailscale IP（选填，留空自动识别）</label>
          <input class="f-input" value="${escapeHtml(agentConfig.local_agent?.tailscale_ip || '')}" placeholder="${escapeHtml(((lastData?.hosts || []).find(h => h.is_local)?.auto_tailscale_ip) ? '已自动识别：' + (lastData.hosts.find(h => h.is_local).auto_tailscale_ip) : '例如：100.88.1.1')}" oninput="agentConfig.local_agent.tailscale_ip=this.value.trim(); markDirty(true);">
        </div>
        <div class="field full">
          <label>默认启用指标（用于本机及新增服务器）</label>
          <div style="display:flex;gap:18px;flex-wrap:wrap;padding-top:4px">
            ${['gpu','cpu','memory','disk'].map(k => `
              <label class="toggle-switch">
                <input type="checkbox" ${metricSettings[k] !== false ? 'checked' : ''} onchange="metricSettings['${k}']=this.checked; markDirty(true);">
                <span class="toggle-knob"></span>
                <span class="toggle-label">${{gpu:'GPU',cpu:'CPU',memory:'内存',disk:'硬盘'}[k]}</span>
              </label>
            `).join('')}
          </div>
        </div>
      </div>
    </div>

    <div class="form-section">
      <div class="form-section-title"><span>3. 配置文件备份、迁移与导入</span></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:8px">
        <button class="btn-secondary" onclick="exportServerConfig()">&#11015; 导出完整配置 JSON</button>
        <button class="btn-secondary" onclick="document.getElementById('config-import-file').click()">&#11014; 从 JSON 恢复配置</button>
        <button class="btn-secondary" onclick="importSshConfig(false)">从 ~/.ssh/config 增量导入</button>
        <button class="btn-secondary" onclick="resetManualCardOrder()">重置看板手动拖拽排序</button>
      </div>
      <div class="field-hint">导出的配置文件包含服务器列表、网段拓扑、任务预设与通知配置（若保存了密码或 Token，导出文件中包含可用凭据，请妥善保管）。</div>
    </div>
  `;
}

function resetManualCardOrder() {
  hostOrder = [];
  localStorage.removeItem('gnvitop-order');
  if (typeof scheduleSaveUiPrefs === 'function') {
    scheduleSaveUiPrefs({host_order: []});
  }
  if (lastData) renderHosts(lastData.hosts);
  showToast('已恢复默认智能排序');
}

async function exportServerConfig() {
  try {
    if (hasUnsavedChanges) {
      const ok = await saveAllConfigs(true);
      if (!ok) return;
    }
    const resp = await fetch('/api/config/export');
    if (!resp.ok) throw new Error('导出请求失败');
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const date = new Date().toISOString().slice(0, 10);
    const link = document.createElement('a');
    link.href = url;
    link.download = `gnvitop-config-${date}.json`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    showToast('配置 JSON 已导出');
  } catch (e) {
    showToast('导出失败：' + e.message);
  }
}

async function importConfigFile(file) {
  if (!file) return;
  if (!(await uiConfirm('导入此配置文件将覆盖当前全部服务器与工作台配置，确定继续？'))) return;
  try {
    const payload = JSON.parse(await file.text());
    const resp = await fetch('/api/config/import', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || '导入失败');
    applyLoadedConfig(data);
    if (Array.isArray(data.cached_hosts)) {
      lastData = {hosts: data.cached_hosts, updated_at: data.updated_at};
      renderSummary(lastData.hosts);
      renderZoneFilterBar(lastData.hosts);
      renderHosts(lastData.hosts);
      scheduleConnectingHostsPoll();
    }
    switchManagerTab(currentManagerTab);
    showToast('配置已成功导入并生效');
  } catch (e) {
    showToast('导入失败：' + e.message);
  }
}

async function importSshConfig(replace) {
  const msg = replace
    ? '用 ~/.ssh/config 替换当前全部服务器列表？'
    : '从 ~/.ssh/config 增量导入新主机？（不会覆盖已有同地址主机）';
  if (!(await uiConfirm(msg))) return;
  try {
    const resp = await fetch('/api/config/import-ssh', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({replace: !!replace}),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || '导入失败');
    applyLoadedConfig(data);
    if (Array.isArray(data.cached_hosts)) {
      lastData = {hosts: data.cached_hosts, updated_at: data.updated_at};
      renderSummary(lastData.hosts);
      renderZoneFilterBar(lastData.hosts);
      renderHosts(lastData.hosts);
      scheduleConnectingHostsPoll();
    }
    switchManagerTab(currentManagerTab);
    showToast('SSH 配置导入完成');
  } catch (e) {
    showToast('导入失败：' + e.message);
  }
}
