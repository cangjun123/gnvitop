// Universal tooltip for [data-tip] elements
(function() {
  const tip = document.createElement('div');
  tip.id = 'ui-tooltip';
  document.body.appendChild(tip);
  let hideTimer;
  const dismissTip = () => {
    clearTimeout(hideTimer);
    tip.classList.remove('visible');
  };
  document.addEventListener('mouseover', e => {
    if (window.matchMedia && window.matchMedia('(hover: none)').matches) return;
    const el = e.target.closest('[data-tip]');
    if (!el) return;
    clearTimeout(hideTimer);
    tip.textContent = el.dataset.tip;
    tip.classList.add('visible');
  });
  document.addEventListener('mousemove', e => {
    if (!tip.classList.contains('visible')) return;
    const x = e.clientX + 14, y = e.clientY + 14;
    const r = tip.getBoundingClientRect();
    tip.style.left = (x + r.width > window.innerWidth ? x - r.width - 20 : x) + 'px';
    tip.style.top  = (y + r.height > window.innerHeight ? y - r.height - 20 : y) + 'px';
  });
  document.addEventListener('mouseout', e => {
    const el = e.target.closest('[data-tip]');
    if (!el) return;
    hideTimer = setTimeout(() => tip.classList.remove('visible'), 100);
  });
  document.addEventListener('click', dismissTip, true);
  document.addEventListener('touchstart', dismissTip, {passive: true});
  document.addEventListener('keydown', dismissTip, true);
})();

let toastTimer = null;
function showToast(msg) {
  const el = document.getElementById('ui-toast');
  if (!el) return;
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 2800);
}

// Universal clipboard helper (works in embedded WebViews and non-HTTPS LAN IPs under --host 0.0.0.0)
async function copyTextSafe(text) {
  const str = String(text ?? '');
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(str);
      return true;
    } catch (e) {}
  }
  try {
    const ta = document.createElement('textarea');
    ta.value = str;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    ta.setSelectionRange(0, str.length);
    const ok = document.execCommand('copy');
    ta.remove();
    return !!ok;
  } catch (e) {
    return false;
  }
}

// Embedded-WebView-safe async confirm & prompt dialogs (replaces native window.prompt/confirm)
let _activeDialogResolve = null;
function _openUiDialog({message, isPrompt = false, defaultValue = ''}) {
  return new Promise(resolve => {
    const overlay = document.getElementById('ui-dialog-overlay');
    const msgEl = document.getElementById('ui-dialog-message');
    const inputEl = document.getElementById('ui-dialog-input');
    const okBtn = document.getElementById('ui-dialog-ok');
    const cancelBtn = document.getElementById('ui-dialog-cancel');
    if (!overlay) {
      resolve(isPrompt ? window.prompt(message, defaultValue) : window.confirm(message));
      return;
    }
    _activeDialogResolve = val => {
      _activeDialogResolve = null;
      overlay.classList.remove('open');
      resolve(val);
    };
    msgEl.textContent = message;
    if (isPrompt) {
      inputEl.style.display = 'block';
      inputEl.value = defaultValue || '';
      setTimeout(() => { inputEl.focus(); inputEl.select(); }, 20);
    } else {
      inputEl.style.display = 'none';
    }
    okBtn.onclick = () => _activeDialogResolve && _activeDialogResolve(isPrompt ? inputEl.value : true);
    cancelBtn.onclick = () => _activeDialogResolve && _activeDialogResolve(isPrompt ? null : false);
    inputEl.onkeydown = e => {
      if (e.key === 'Enter') { e.preventDefault(); okBtn.click(); }
      else if (e.key === 'Escape') { e.preventDefault(); cancelBtn.click(); }
    };
    overlay.classList.add('open');
    if (!isPrompt) setTimeout(() => okBtn.focus(), 20);
  });
}

function uiConfirm(message) {
  return _openUiDialog({message, isPrompt: false});
}

function uiPrompt(message, defaultValue = '') {
  return _openUiDialog({message, isPrompt: true, defaultValue});
}

// ── State ──
let autoRefreshTimer = null;
let autoRefreshEnabled = localStorage.getItem('gnvitop-auto-refresh') !== 'false';
let currentMode = localStorage.getItem('gnvitop-mode') || 'normal';
let lastData = null;
let isFirstRender = true;
let refreshIntervalSecs = parseInt(localStorage.getItem('gnvitop-interval') || '30', 10);
let hostOrder = JSON.parse(localStorage.getItem('gnvitop-order') || '[]');
let currentTheme = localStorage.getItem('gnvitop-theme') || 'dark';
let activeZoneFilter = '__ALL__';
let hostSearchQuery = '';
let connectingPollTimer = null;

// Managed config state (edited in Management Center)
let serverConfigs = [];
let savedConfigSnapshot = null;
let selectedServerIndex = 0;
let monitorLocal = true;
let openBrowserOnStart = true;
let metricSettings = {gpu: true, cpu: true, memory: true, disk: true};
let localDiskPath = '~';
let zonesConfig = [];
let promptStylePresets = {};
let agentConfig = {
  master_host: 'localhost',
  master_zone: '',
  modelscope_repo: '',
  transfer_note: '',
  extra_rules: '',
  include_notify_cmd: true,
  auto_export_enabled: true,
  auto_export_path: '~/.gnvitop/CLUSTER_PROMPT.md',
  active_preset: 'default',
  presets: [],
  local_agent: {
    zone: '', lan_ip: '', tailscale_ip: '', egress_mode: 'direct', egress_peer: '', egress_port: 7890,
    egress_proxy_url: '', python_env: '', workdir: '', agent_enabled: false, allowed_gpus: null, agent_note: ''
  },
  prompt_options: {
    style: 'standard',
    show_rules: true,
    show_topology: true,
    show_ssh: true,
    show_ephemeral: true,
    show_gpus: true,
    show_forbidden_gpus: true,
    show_env: true,
    show_disk: true,
    show_proxy: true,
    proxy_only_when_needed: false,
    show_note: true,
    show_cmd_template: false,
    doc_template: '',
    rules_text: '',
    host_template: '',
    cmd_template: ''
  }
};
let webhookConfig = {
  enabled: false,
  provider: 'ntfy',
  ntfy_server: 'https://ntfy.sh',
  ntfy_topic: '',
  ntfy_auth_type: 'none',
  ntfy_username: '',
  ntfy_password: '',
  ntfy_token: '',
  has_ntfy_password: false,
  has_ntfy_token: false,
  ntfy_priority: 3,
  ntfy_tags: 'computer,bell',
  webhook_url: '',
  webhook_headers: {},
  webhook_template: '',
  cooldown_minutes: 30,
  confirm_samples: 2,
  events: {
    gpu_idle: true, gpu_idle_watched_only: false, gpu_idle_allowed_only: true, watched_hosts: [],
    host_offline: true, host_recover: true,
    disk_low: true, disk_low_gb: 20,
    gpu_overheat: false, gpu_overheat_c: 85,
    ephemeral_expiring: true, ephemeral_warn_hours: 2,
    gpu_hang: true, gpu_hang_minutes: 20
  }
};
let meshScope = 'master';
let meshSyncConfig = true;
let meshState = null;
let meshLoading = false;
let hasUnsavedChanges = false;
let currentManagerTab = 'servers';
let tunnelStatuses = {};
let tunnelStatusTimer = null;
let promptPreviewTimer = null;
let lastRenderedPrompt = '';
let agentGlobalExpanded = false;
let agentTemplateExpanded = false;
let lastFocusedTemplateId = null;

let historyHost = null;
let historyRange = '1h';
let historyRequest = null;

let collapsedHosts = new Set(JSON.parse(localStorage.getItem('gnvitop-collapsed') || '[]'));
let watchedHosts = new Set(JSON.parse(localStorage.getItem('gnvitop-watched') || '[]'));
let prevAvailability = {};
let notifyEnabled = localStorage.getItem('gnvitop-notify') === 'true';

// Cross-device UI preferences sync state (PC tray WebView <-> Tailscale mobile/other devices)
let serverUiPrefsUpdatedAt = 0;
let _uiPrefsSaveTimer = null;
let _uiPrefsPendingPatch = {};
let _uiPrefsSaving = false;

function _sameStringList(a, b) {
  if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) {
    if (a[i] !== b[i]) return false;
  }
  return true;
}

function applyServerUiPrefs(uiPrefs, renderNow = false) {
  if (!uiPrefs || typeof uiPrefs !== 'object') return false;
  const remoteTs = Number(uiPrefs.updated_at || 0);
  if (remoteTs <= 0) {
    // One-time auto-seed from existing browser localStorage if server has never stored ui_prefs
    if ((hostOrder.length > 0 || collapsedHosts.size > 0 || watchedHosts.size > 0) && !_uiPrefsSaveTimer && !_uiPrefsSaving && typeof fetch === 'function') {
      _uiPrefsSaving = true;
      fetch('/api/config/ui-prefs', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          host_order: hostOrder,
          collapsed_hosts: [...collapsedHosts],
          watched_hosts: [...watchedHosts],
          if_uninitialized: true,
        }),
      })
        .then(r => r.json())
        .then(d => {
          if (d && d.ui_prefs && Number(d.ui_prefs.updated_at || 0) > 0) {
            applyServerUiPrefs(d.ui_prefs, false);
          }
        })
        .catch(() => {})
        .finally(() => { _uiPrefsSaving = false; });
    }
    return false;
  }
  // Do not overwrite pending/in-flight local edits or older snapshots
  if (_uiPrefsSaveTimer || _uiPrefsSaving || remoteTs <= serverUiPrefsUpdatedAt) return false;
  serverUiPrefsUpdatedAt = remoteTs;

  const nextOrder = Array.isArray(uiPrefs.host_order) ? uiPrefs.host_order.map(String) : [];
  const nextCollapsed = Array.isArray(uiPrefs.collapsed_hosts) ? uiPrefs.collapsed_hosts.map(String) : [];
  const nextWatched = Array.isArray(uiPrefs.watched_hosts) ? uiPrefs.watched_hosts.map(String) : [];

  let changed = false;
  if (!_sameStringList(hostOrder, nextOrder)) {
    hostOrder = nextOrder;
    try { localStorage.setItem('gnvitop-order', JSON.stringify(hostOrder)); } catch (e) {}
    changed = true;
  }
  if (!_sameStringList([...collapsedHosts], nextCollapsed)) {
    collapsedHosts = new Set(nextCollapsed);
    try { localStorage.setItem('gnvitop-collapsed', JSON.stringify(nextCollapsed)); } catch (e) {}
    changed = true;
  }
  if (!_sameStringList([...watchedHosts], nextWatched)) {
    watchedHosts = new Set(nextWatched);
    try { localStorage.setItem('gnvitop-watched', JSON.stringify(nextWatched)); } catch (e) {}
    changed = true;
  }
  if (changed && renderNow && lastData && Array.isArray(lastData.hosts) && typeof renderHosts === 'function') {
    renderHosts(lastData.hosts);
  }
  return changed;
}

function scheduleSaveUiPrefs(patch = {}) {
  Object.assign(_uiPrefsPendingPatch, patch || {});
  serverUiPrefsUpdatedAt = Math.max(serverUiPrefsUpdatedAt, Date.now() / 1000);
  clearTimeout(_uiPrefsSaveTimer);
  _uiPrefsSaveTimer = setTimeout(async () => {
    const body = Object.assign({
      host_order: hostOrder,
      collapsed_hosts: [...collapsedHosts],
      watched_hosts: [...watchedHosts],
    }, _uiPrefsPendingPatch);
    _uiPrefsPendingPatch = {};
    _uiPrefsSaveTimer = null;
    if (typeof fetch !== 'function') return;
    _uiPrefsSaving = true;
    try {
      const resp = await fetch('/api/config/ui-prefs', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body),
      });
      const data = await resp.json().catch(() => ({}));
      if (data && data.ui_prefs && Number(data.ui_prefs.updated_at || 0) > 0) {
        serverUiPrefsUpdatedAt = Math.max(serverUiPrefsUpdatedAt, Number(data.ui_prefs.updated_at));
      }
    } catch (e) {
    } finally {
      _uiPrefsSaving = false;
    }
  }, 250);
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
}

// Safe single-quoted JS string literal encoder for double-quoted HTML attributes (e.g. onclick="fn('${escapeJsAttr(x)}')")
function escapeJsAttr(value) {
  return String(value ?? '')
    .replace(/\\/g, '\\\\')
    .replace(/'/g, "\\'")
    .replace(/\r/g, '\\r')
    .replace(/\n/g, '\\n')
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029')
    .replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
}

function deepClone(obj) {
  return JSON.parse(JSON.stringify(obj));
}

function normalizeMetricConfig(metrics) {
  return Object.assign({gpu: true, cpu: true, memory: true, disk: true}, metrics || {});
}

function setTheme(theme) {
  currentTheme = theme === 'light' ? 'light' : 'dark';
  document.documentElement.classList.toggle('theme-light', currentTheme === 'light');
  localStorage.setItem('gnvitop-theme', currentTheme);
  const darkBtn = document.getElementById('theme-dark');
  const lightBtn = document.getElementById('theme-light');
  if (darkBtn) darkBtn.classList.toggle('active', currentTheme === 'dark');
  if (lightBtn) lightBtn.classList.toggle('active', currentTheme === 'light');
  if (currentManagerTab === 'general') renderGeneralPane();
}

function setMode(mode) {
  currentMode = mode === 'compact' ? 'compact' : 'normal';
  document.body.classList.toggle('compact', currentMode === 'compact');
  const normalBtn = document.getElementById('mode-normal');
  const compactBtn = document.getElementById('mode-compact');
  if (normalBtn) normalBtn.classList.toggle('active', currentMode === 'normal');
  if (compactBtn) compactBtn.classList.toggle('active', currentMode === 'compact');
  localStorage.setItem('gnvitop-mode', currentMode);
  if (lastData) { renderSummary(lastData.hosts); renderHosts(lastData.hosts); }
  if (currentManagerTab === 'general') renderGeneralPane();
}

function markDirty(dirty = true) {
  hasUnsavedChanges = !!dirty;
  const badge = document.getElementById('dirty-badge');
  const discardBtn = document.getElementById('btn-discard-changes');
  if (badge) badge.classList.toggle('visible', hasUnsavedChanges);
  if (discardBtn) discardBtn.style.display = hasUnsavedChanges ? 'inline-block' : 'none';
  refreshZonesDatalist();
}

function refreshZonesDatalist() {
  const dl = document.getElementById('zones-datalist');
  if (!dl) return;
  const names = new Set((zonesConfig || []).map(z => z.name).filter(Boolean));
  (serverConfigs || []).forEach(h => { if (h.zone) names.add(h.zone); });
  dl.innerHTML = [...names].map(n => `<option value="${escapeHtml(n)}"></option>`).join('');
}

// ── Management Center Navigation ──
function openManager(tab = 'servers', targetAlias = null) {
  const overlay = document.getElementById('manager-overlay');
  if (!overlay) return;
  overlay.classList.add('open');
  if (targetAlias != null) {
    const idx = serverConfigs.findIndex(h => h.alias === targetAlias);
    if (idx >= 0) selectedServerIndex = idx;
  }
  switchManagerTab(tab);
  refreshTunnelStatuses();
  if (!tunnelStatusTimer) tunnelStatusTimer = setInterval(refreshTunnelStatuses, 3500);
}

function openServerEditor(alias) {
  if (alias === 'localhost') {
    openManager('agent');
    return;
  }
  openManager('servers', alias);
}

async function closeManager() {
  if (hasUnsavedChanges && !(await uiConfirm('有尚未保存的配置更改，确定直接关闭吗？'))) return;
  if (hasUnsavedChanges && savedConfigSnapshot) applyLoadedConfig(savedConfigSnapshot);
  const overlay = document.getElementById('manager-overlay');
  if (overlay) overlay.classList.remove('open');
  if (tunnelStatusTimer) {
    clearInterval(tunnelStatusTimer);
    tunnelStatusTimer = null;
  }
}

let _overlayMouseDown = false;
const _BACKDROP_OVERLAY_IDS = new Set(['manager-overlay', 'history-overlay', 'cluster-overlay', 'events-overlay']);
function overlayMouseDown(event) {
  _overlayMouseDown = _BACKDROP_OVERLAY_IDS.has(event.target.id);
}
function closeManagerOnBackdrop(event) {
  if (_overlayMouseDown && event.target.id === 'manager-overlay') closeManager();
  _overlayMouseDown = false;
}

document.addEventListener('keydown', event => {
  if (_activeDialogResolve && event.key === 'Escape') {
    event.preventDefault();
    document.getElementById('ui-dialog-cancel')?.click();
    return;
  }
  const overlay = document.getElementById('manager-overlay');
  const isManagerOpen = overlay && overlay.classList.contains('open');
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's' && isManagerOpen) {
    event.preventDefault();
    saveAllConfigs();
    return;
  }
  if (event.key === 'Escape') {
    if (document.getElementById('proc-detail-overlay')?.classList.contains('open')) {
      if (typeof closeProcessDetailSheet === 'function') closeProcessDetailSheet();
    } else if (document.getElementById('quick-ssh-overlay')?.classList.contains('open')) {
      closeQuickSshModal();
    } else if (document.getElementById('events-overlay')?.classList.contains('open')) {
      if (typeof closeEventsTimeline === 'function') closeEventsTimeline();
    } else if (document.getElementById('cluster-overlay')?.classList.contains('open')) {
      if (typeof closeClusterReport === 'function') closeClusterReport();
    } else if (document.getElementById('history-overlay')?.classList.contains('open')) {
      closeHistory();
    } else if (isManagerOpen) {
      closeManager();
    }
  }
});

function switchManagerTab(tab) {
  currentManagerTab = tab;
  document.querySelectorAll('.manager-nav .nav-tab').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.tab === tab);
  });
  document.querySelectorAll('.manager-pane').forEach(pane => {
    pane.classList.toggle('active', pane.id === 'pane-' + tab);
  });
  if (tab === 'servers') {
    renderServerSidebar();
    renderServerDetail();
  } else if (tab === 'mesh') {
    renderMeshPane();
  } else if (tab === 'agent') {
    renderAgentStudio();
    schedulePromptPreview(0);
  } else if (tab === 'notify') {
    renderNotifyPane();
  } else if (tab === 'general') {
    renderGeneralPane();
  }
}

// ── Load & Save Full Config ──
function applyLoadedConfig(data) {
  serverConfigs = (data.hosts || []).map(h => Object.assign({
    zone: '', lan_ip: '', tailscale_ip: '', egress_mode: h.tunnel_enabled ? 'tunnel' : 'direct',
    egress_peer: '', egress_port: 7890, egress_proxy_url: '',
    python_env: '', workdir: '', is_ephemeral: false, expires_at: '',
    agent_enabled: true, allowed_gpus: null, agent_note: '', password: ''
  }, h));
  monitorLocal = data.monitor_local !== false;
  openBrowserOnStart = data.open_browser !== false;
  metricSettings = normalizeMetricConfig(data.metrics);
  localDiskPath = data.local_disk_path || data.disk_path || '~';
  zonesConfig = data.zones || [];
  if (data.prompt_style_presets) {
    promptStylePresets = data.prompt_style_presets;
  }
  if (data.agent_config) {
    agentConfig = Object.assign({}, agentConfig, data.agent_config, {
      local_agent: Object.assign({}, agentConfig.local_agent, (data.agent_config || {}).local_agent || {}),
      prompt_options: Object.assign({}, agentConfig.prompt_options, (data.agent_config || {}).prompt_options || {})
    });
  }
  if (data.webhook_config) {
    webhookConfig = Object.assign({}, webhookConfig, data.webhook_config, {
      ntfy_password: '',
      ntfy_token: '',
      events: Object.assign({}, webhookConfig.events, (data.webhook_config || {}).events || {})
    });
  }
  if (data.ui_prefs) {
    applyServerUiPrefs(data.ui_prefs, false);
  }
  if (selectedServerIndex >= serverConfigs.length) {
    selectedServerIndex = Math.max(0, serverConfigs.length - 1);
  }
  savedConfigSnapshot = deepClone({
    hosts: serverConfigs, monitor_local: monitorLocal, open_browser: openBrowserOnStart,
    metrics: metricSettings, local_disk_path: localDiskPath, zones: zonesConfig,
    agent_config: agentConfig, webhook_config: webhookConfig
  });
  markDirty(false);
}

async function loadServerConfigs() {
  try {
    const resp = await fetch('/api/config/hosts');
    const data = await resp.json();
    applyLoadedConfig(data);
    if (document.getElementById('manager-overlay').classList.contains('open')) {
      switchManagerTab(currentManagerTab);
    }
  } catch (e) {
    console.error('Failed to load configs:', e);
  }
}

function serializeHostForSave(host) {
  return {
    alias: (host.alias || '').trim(),
    hostname: (host.hostname || '').trim(),
    user: (host.user || '').trim(),
    port: parseInt(host.port || 22, 10),
    identity_file: (host.identity_file || '').trim(),
    password: host.password ? host.password : (host.has_password ? '__KEEP__' : ''),
    proxy_jump: (host.proxy_jump || '').trim(),
    proxy_command: (host.proxy_command || '').trim(),
    enabled: host.enabled !== false,
    disk_path: (host.disk_path || '~').trim() || '~',
    metrics: normalizeMetricConfig(host.metrics || metricSettings),
    tunnel_enabled: host.tunnel_enabled === true || host.egress_mode === 'tunnel',
    tunnel_port: parseInt(host.tunnel_port || 7890, 10),
    zone: (host.zone || '').trim(),
    lan_ip: (host.lan_ip || '').trim(),
    tailscale_ip: (host.tailscale_ip || '').trim(),
    egress_mode: host.egress_mode || 'direct',
    egress_peer: (host.egress_peer || '').trim(),
    egress_port: parseInt(host.egress_port || 7890, 10),
    egress_proxy_url: (host.egress_proxy_url || '').trim(),
    python_env: (host.python_env || '').trim(),
    workdir: (host.workdir || '').trim(),
    is_ephemeral: host.is_ephemeral === true,
    expires_at: (host.expires_at || '').trim(),
    agent_enabled: host.agent_enabled !== false,
    allowed_gpus: host.allowed_gpus,
    agent_note: (host.agent_note || '').trim(),
  };
}

function serializeWebhookForSave() {
  const out = deepClone(webhookConfig);
  out.ntfy_password = webhookConfig.ntfy_password
    ? webhookConfig.ntfy_password
    : (webhookConfig.has_ntfy_password ? '__KEEP__' : '');
  out.ntfy_token = webhookConfig.ntfy_token
    ? webhookConfig.ntfy_token
    : (webhookConfig.has_ntfy_token ? '__KEEP__' : '');
  delete out.has_ntfy_password;
  delete out.has_ntfy_token;
  return out;
}

async function saveAllConfigs(silentToast = false) {
  const btn = document.getElementById('btn-save-all');
  const msgEl = document.getElementById('manager-status-msg');
  if (btn) { btn.disabled = true; btn.textContent = '正在保存…'; }
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 15000);
  try {
    // Sync browser watchedHosts into webhookConfig if watched_only is enabled
    if (!webhookConfig.events) webhookConfig.events = {};
    webhookConfig.events.watched_hosts = [...watchedHosts];
    const body = {
      hosts: serverConfigs.map(serializeHostForSave),
      monitor_local: monitorLocal,
      open_browser: openBrowserOnStart,
      metrics: metricSettings,
      local_disk_path: localDiskPath,
      zones: zonesConfig,
      agent_config: agentConfig,
      webhook_config: serializeWebhookForSave(),
    };
    const resp = await fetch('/api/config/hosts', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body),
      signal: ctrl.signal,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || '保存失败');
    applyLoadedConfig(data);

    // Immediately render reconciled hosts (new hosts show "连接中…" right away, deleted hosts vanish immediately!)
    if (Array.isArray(data.cached_hosts)) {
      lastData = {hosts: data.cached_hosts, updated_at: data.updated_at || (Date.now() / 1000)};
      renderSummary(lastData.hosts);
      renderZoneFilterBar(lastData.hosts);
      renderHosts(lastData.hosts);
      if (data.updated_at) updateTime(data.updated_at);
      scheduleConnectingHostsPoll();
    }

    switchManagerTab(currentManagerTab);
    if (!silentToast) {
      showToast(data.exported_prompt_path ? '已保存设置并同步更新提示词文件' : '设置已保存并立即生效');
    }
    if (msgEl) msgEl.textContent = '上次保存于 ' + new Date().toLocaleTimeString();
    return true;
  } catch (e) {
    const msg = e.name === 'AbortError' ? '保存请求超时，请检查后台进程状态' : e.message;
    showToast('保存失败：' + msg);
    return false;
  } finally {
    clearTimeout(timer);
    if (btn) { btn.disabled = false; btn.innerHTML = '&#128190; 保存全部设置'; }
  }
}

function discardConfigChanges() {
  if (!savedConfigSnapshot) return;
  applyLoadedConfig(savedConfigSnapshot);
  switchManagerTab(currentManagerTab);
  showToast('已放弃未保存的修改');
}
