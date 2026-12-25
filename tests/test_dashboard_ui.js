// Run with: node --test tests/test_dashboard_ui.js
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');

const staticDir = path.join(__dirname, '../gnvitop/static');
const indexHtml = fs.readFileSync(path.join(staticDir, 'index.html'), 'utf8');
const coreJs = fs.readFileSync(path.join(staticDir, 'core.js'), 'utf8');
const managerJs = fs.readFileSync(path.join(staticDir, 'manager.js'), 'utf8');
const clusterJs = fs.readFileSync(path.join(staticDir, 'cluster.js'), 'utf8');
const historyJs = fs.readFileSync(path.join(staticDir, 'history.js'), 'utf8');
const cardsJs = fs.readFileSync(path.join(staticDir, 'cards.js'), 'utf8');

test('all modular dashboard scripts have valid JavaScript syntax', () => {
  const inlineScripts = [...indexHtml.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
  assert.ok(inlineScripts.length >= 1);
  inlineScripts.forEach(code => new vm.Script(code));
  [
    ['core.js', coreJs],
    ['manager.js', managerJs],
    ['cluster.js', clusterJs],
    ['history.js', historyJs],
    ['cards.js', cardsJs],
  ].forEach(([name, code]) => new vm.Script(code, {filename: name}));
});

test('host card header does not collapse on general header click, only via dedicated collapse button, and exposes touch reorder buttons', () => {
  assert.doesNotMatch(cardsJs, /class="host-header"[^>]*onclick=/);
  assert.match(cardsJs, /class="icon-btn collapse-btn"[^>]*onclick="toggleCollapse\(/);
  assert.match(cardsJs, /class="touch-move-btns"/);
  assert.match(cardsJs, /onclick="moveHostCard\(/);
});

test('wide management center, cluster report, event timeline, and mobile process detail sheet exist in HTML', () => {
  assert.match(indexHtml, /class="manager-modal"/);
  assert.match(indexHtml, /id="pane-servers"/);
  assert.match(indexHtml, /id="pane-mesh"/);
  assert.match(indexHtml, /id="pane-agent"/);
  assert.match(indexHtml, /id="pane-notify"/);
  assert.match(indexHtml, /id="pane-general"/);
  assert.match(indexHtml, /id="ui-dialog-overlay"/);
  assert.match(indexHtml, /id="quick-ssh-overlay"/);
  assert.match(indexHtml, /id="cluster-overlay"/);
  assert.match(indexHtml, /id="events-overlay"/);
  assert.match(indexHtml, /id="proc-detail-overlay"/);
  assert.match(cardsJs, /class="gpu-hang-tag"/);
});

test('GPU preset selection and toggle logic handles null (all) and explicit index arrays cleanly', () => {
  const start = managerJs.indexOf('function getActivePresetObj()');
  const end = managerJs.indexOf('function pickOnlyIdleGpusForHost(');
  const snippet = managerJs.slice(start, end);

  const ctx = vm.createContext({
    monitorLocal: false,
    serverConfigs: [
      {alias: 'srv-a', enabled: true, agent_enabled: true, allowed_gpus: null},
    ],
    agentConfig: {
      active_preset: 'default',
      presets: [
        {id: 'p1', name: '微调', enabled_hosts: ['srv-a'], host_gpus: {}},
      ],
      local_agent: {agent_enabled: false, allowed_gpus: null},
    },
    markDirty() {},
    renderAgentStudio() {},
    schedulePromptPreview() {},
    deepClone: o => JSON.parse(JSON.stringify(o)),
  });

  vm.runInContext(snippet, ctx);

  // Initially all 4 GPUs allowed (null) -> toggling GPU 1 off yields [0, 2, 3]
  ctx.toggleSingleGpuForAgent('srv-a', 1, 4);
  assert.deepEqual(Array.from(ctx.serverConfigs[0].allowed_gpus), [0, 2, 3]);

  // Toggling GPU 1 back on restores full 4-GPU selection -> normalized back to null
  ctx.toggleSingleGpuForAgent('srv-a', 1, 4);
  assert.equal(ctx.serverConfigs[0].allowed_gpus, null);

  // Switching to preset p1 isolates GPU changes inside preset p1 without mutating global host default
  ctx.agentConfig.active_preset = 'p1';
  ctx.toggleSingleGpuForAgent('srv-a', 0, 4);
  assert.equal(ctx.serverConfigs[0].allowed_gpus, null);
  assert.deepEqual(Array.from(ctx.agentConfig.presets[0].host_gpus['srv-a']), [1, 2, 3]);
});

test('parseQuickSshCommand and formatElapsedCompact parse rental SSH commands and process runtimes accurately', () => {
  const sshStart = managerJs.indexOf('function parseQuickSshCommand(raw)');
  const sshEnd = managerJs.indexOf('function setQuickSshDurationHours(');
  const durStart = cardsJs.indexOf('function formatElapsedCompact(secs)');
  const durEnd = cardsJs.indexOf('function renderProcessUsers(');

  const ctx = vm.createContext({
    URL,
    serverConfigs: [{alias: 'autodl-42819'}],
  });
  vm.runInContext(managerJs.slice(sshStart, sshEnd) + '\n' + cardsJs.slice(durStart, durEnd), ctx);

  const p1 = ctx.parseQuickSshCommand('ssh -p 42819 root@connect.westb.seetacloud.com');
  assert.equal(p1.hostname, 'connect.westb.seetacloud.com');
  assert.equal(p1.user, 'root');
  assert.equal(p1.port, 42819);
  assert.equal(p1.suggestedAlias, 'autodl-42819-2');

  const p2 = ctx.parseQuickSshCommand('ssh -p22022 -i ~/.ssh/id_ed25519 -J gw-b1 alice@192.168.2.55');
  assert.equal(p2.hostname, '192.168.2.55');
  assert.equal(p2.user, 'alice');
  assert.equal(p2.port, 22022);
  assert.equal(p2.identity_file, '~/.ssh/id_ed25519');
  assert.equal(p2.proxy_jump, 'gw-b1');
  assert.equal(p2.suggestedAlias, 'srv-55-22022');

  const p3 = ctx.parseQuickSshCommand('ssh://ubuntu@gpu-box.lab.local:6022');
  assert.equal(p3.hostname, 'gpu-box.lab.local');
  assert.equal(p3.user, 'ubuntu');
  assert.equal(p3.port, 6022);
  assert.equal(p3.suggestedAlias, 'gpu-box-6022');

  assert.equal(ctx.formatElapsedCompact(45), '45s');
  assert.equal(ctx.formatElapsedCompact(1080), '18m');
  assert.equal(ctx.formatElapsedCompact(3 * 3600 + 12 * 60), '3h12m');
  assert.equal(ctx.formatElapsedCompact(2 * 86400 + 4 * 3600), '2d4h');
});

test('cross-device applyServerUiPrefs seeds once when uninitialized and syncs newer server order/collapsed/watched sets', async () => {
  const syncStart = coreJs.indexOf('let collapsedHosts =');
  const syncEnd = coreJs.indexOf('function escapeHtml(');
  const posted = [];
  const storage = new Map([
    ['gnvitop-collapsed', '["srv-a"]'],
    ['gnvitop-watched', '["srv-b"]'],
  ]);

  let renderHostsCalls = 0;
  const ctx = vm.createContext({
    hostOrder: ['srv-b', 'srv-a'],
    lastData: {hosts: [{alias: 'srv-a'}, {alias: 'srv-b'}]},
    localStorage: {
      getItem: k => storage.get(k) || null,
      setItem: (k, v) => storage.set(k, v),
    },
    renderHosts() { renderHostsCalls++; },
    fetch: async (url, opts) => {
      posted.push({url, body: JSON.parse(opts.body)});
      return {ok: true, json: async () => ({ui_prefs: {updated_at: 100, host_order: ['srv-b', 'srv-a'], collapsed_hosts: ['srv-a'], watched_hosts: ['srv-b']}})};
    },
    setTimeout,
    clearTimeout,
  });

  vm.runInContext(coreJs.slice(syncStart, syncEnd), ctx);

  // Server updated_at == 0 triggers one-time auto-seed with if_uninitialized=true
  ctx.applyServerUiPrefs({updated_at: 0, host_order: [], collapsed_hosts: [], watched_hosts: []}, false);
  await new Promise(r => setTimeout(r, 10));
  assert.equal(posted.length, 1);
  assert.equal(posted[0].body.if_uninitialized, true);
  assert.deepEqual(Array.from(posted[0].body.host_order), ['srv-b', 'srv-a']);

  // Newer cross-device snapshot updates local state and triggers re-render
  const changed = ctx.applyServerUiPrefs({
    updated_at: 250,
    host_order: ['srv-a', 'srv-b'],
    collapsed_hosts: [],
    watched_hosts: ['srv-a'],
  }, true);
  assert.equal(changed, true);
  assert.deepEqual(Array.from(ctx.hostOrder), ['srv-a', 'srv-b']);
  assert.equal(vm.runInContext('collapsedHosts.size', ctx), 0);
  assert.equal(vm.runInContext("watchedHosts.has('srv-a')", ctx), true);
  assert.equal(renderHostsCalls, 1);

  // Older snapshot is ignored
  const stale = ctx.applyServerUiPrefs({updated_at: 200, host_order: ['srv-b']}, true);
  assert.equal(stale, false);
  assert.deepEqual(Array.from(ctx.hostOrder), ['srv-a', 'srv-b']);
});

test('mobile tap-to-inspect openProcessDetailSheet and touch moveHostCard work seamlessly', () => {
  const procStart = cardsJs.indexOf('function _cardsEscJsAttr(');
  const procEnd = cardsJs.indexOf('function renderGPU(');
  const orderStart = cardsJs.indexOf('function _matchesDashboardFilters(');
  const orderEnd = cardsJs.indexOf('function renderHosts(');
  const applyOrderStart = cardsJs.indexOf('function _applyHostOrder(');
  const applyOrderEnd = cardsJs.indexOf('let _dragSrc = null;');
  const moveStart = cardsJs.indexOf('function moveHostCard(');
  const moveEnd = cardsJs.indexOf('function setNotifyEnabled(');
  const fmtMbStart = cardsJs.indexOf('function formatMB(');
  const fmtMbEnd = cardsJs.indexOf('function formatBytes(');

  const elements = new Map();
  const getElementById = id => {
    if (!elements.has(id)) {
      elements.set(id, {innerHTML: '', textContent: '', open: false, classList: {add() { elements.get(id).open = true; }, remove() { elements.get(id).open = false; }}});
    }
    return elements.get(id);
  };

  let savedPatch = null;
  const ctx = vm.createContext({
    document: {getElementById},
    escapeHtml: s => String(s ?? ''),
    activeZoneFilter: '__ALL__',
    hostSearchQuery: '',
    hostOrder: ['srv-a', 'srv-b', 'srv-c'],
    collapsedHosts: new Set(['srv-c']),
    localStorage: {setItem() {}},
    scheduleSaveUiPrefs: patch => { savedPatch = patch; },
    renderHosts() {},
    lastData: {
      hosts: [
        {
          alias: 'srv-a', status: 'ok', user: 'alice',
          gpus: [{
            index: 0, name: 'NVIDIA A100',
            processes: [
              {pid: 4321, user: 'alice', gpu_memory_mb: 24576, elapsed_seconds: 5400, command: 'python -c "import torch; print(\'a&b<c>\')" --lr 2e-5'},
            ],
          }],
        },
        {alias: 'srv-b', status: 'ok', user: 'alice', gpus: []},
        {alias: 'srv-c', status: 'ok', user: 'alice', gpus: []},
      ],
    },
  });

  vm.runInContext(
    [
      cardsJs.slice(fmtMbStart, fmtMbEnd),
      cardsJs.slice(procStart, procEnd),
      cardsJs.slice(orderStart, orderEnd),
      cardsJs.slice(applyOrderStart, applyOrderEnd),
      cardsJs.slice(moveStart, moveEnd),
    ].join('\n'),
    ctx
  );

  // User tag renders clickable openProcessDetailSheet handler alongside desktop data-tip
  const tagHtml = ctx.renderProcessUsers(ctx.lastData.hosts[0].gpus[0].processes, 'alice', 'srv-a', 0);
  assert.match(tagHtml, /openProcessDetailSheet\('srv-a', 0, 'alice'\)/);

  ctx.openProcessDetailSheet('srv-a', 0, 'alice');
  assert.equal(getElementById('proc-detail-overlay').open, true);
  assert.match(getElementById('proc-detail-title').textContent, /srv-a · GPU 0 · alice/);
  const detailHtml = getElementById('proc-detail-body').innerHTML;
  assert.match(detailHtml, /PID 4321/);
  assert.match(detailHtml, /--lr 2e-5/);
  assert.match(detailHtml, /复制命令/);
  // Verify double-quotes, single-quotes, & and < inside command are safely HTML+JS escaped inside onclick="..."
  const onclickMatch = detailHtml.match(/onclick="(copyAddressValue\([^"]+\))"/);
  assert.ok(onclickMatch, 'onclick attribute must not be prematurely closed by double quotes in command');
  const decodedJs = onclickMatch[1]
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&amp;/g, '&');
  let copiedVal = null;
  vm.runInContext(decodedJs, vm.createContext({copyAddressValue: v => { copiedVal = v; }}));
  assert.equal(copiedVal, 'python -c "import torch; print(\'a&b<c>\')" --lr 2e-5');

  // Touch move down swaps srv-a with srv-b (while folded srv-c stays in its folded section)
  ctx.moveHostCard('srv-a', 1);
  assert.deepEqual(Array.from(ctx.hostOrder), ['srv-b', 'srv-a', 'srv-c']);
  assert.deepEqual(Array.from(savedPatch.host_order), ['srv-b', 'srv-a', 'srv-c']);
});

test('cluster analytics report and alert event timeline render KPIs, leaderboards, idle hosts, and unread badge', () => {
  const elements = new Map();
  const getElementById = id => {
    if (!elements.has(id)) {
      elements.set(id, {
        innerHTML: '',
        textContent: '',
        style: {display: 'none'},
        classList: {add() {}, remove() {}, toggle() {}, contains: () => false},
      });
    }
    return elements.get(id);
  };

  const ctx = vm.createContext({
    document: {getElementById, querySelectorAll: () => []},
    localStorage: {getItem: () => '1000', setItem() {}},
    escapeHtml: s => String(s ?? ''),
    lastData: {hosts: [{alias: 'srv-a'}, {alias: 'srv-idle'}]},
    serverConfigs: [],
    AbortController,
    URLSearchParams,
  });

  vm.runInContext(clusterJs, ctx);

  ctx.renderClusterReport({
    range: '24h',
    cutoff: 1000,
    now: 4600,
    bucket_seconds: 300,
    kpi: {
      host_count: 2,
      max_online_gpus: 8,
      avg_util_pct: 52.4,
      peak_util_pct: 96.0,
      peak_mem_used_gb: 310.5,
      max_mem_total_gb: 640.0,
      avg_power_w: 1450,
      peak_power_w: 2100,
      estimated_kwh: 34.8,
      active_users_count: 2,
      total_gpu_hours: 18.5,
      total_sessions_count: 9,
    },
    buckets: [
      {timestamp: 1000, online_hosts: 2, total_hosts: 2, online_gpus: 8, cluster_util_pct: 45.0, total_mem_used_gb: 280, total_mem_total_gb: 640, total_power_w: 1300},
      {timestamp: 4600, online_hosts: 2, total_hosts: 2, online_gpus: 8, cluster_util_pct: 60.0, total_mem_used_gb: 310.5, total_mem_total_gb: 640, total_power_w: 1600},
    ],
    users: [
      {user: 'alice', gpu_hours: 14.0, share_pct: 75.7, session_count: 6, peak_mem_mb: 73728, top_hosts: [{alias: 'srv-a', gpu_hours: 14.0}]},
      {user: 'bob', gpu_hours: 4.5, share_pct: 24.3, session_count: 3, peak_mem_mb: 24576, top_hosts: [{alias: 'srv-idle', gpu_hours: 4.5}]},
    ],
    hosts: [
      {alias: 'srv-a', zone: '机房A', gpu_model: 'NVIDIA A100', max_gpu_count: 4, sample_count: 100, ok_count: 100, online_pct: 100, avg_util_pct: 88.5, peak_util_pct: 99, avg_mem_used_gb: 240, peak_mem_used_gb: 290, max_mem_total_gb: 320, avg_power_w: 1150, peak_power_w: 1500, peak_temp_c: 76, occupied_gpu_hours: 18.5},
      {alias: 'srv-idle', zone: '机房B', gpu_model: 'RTX 4090', max_gpu_count: 4, sample_count: 100, ok_count: 100, online_pct: 100, avg_util_pct: 3.2, peak_util_pct: 12, avg_mem_used_gb: 2, peak_mem_used_gb: 20, max_mem_total_gb: 96, avg_power_w: 300, peak_power_w: 600, peak_temp_c: 44, occupied_gpu_hours: 4.5},
    ],
  });

  const reportHtml = getElementById('cluster-chart').innerHTML;
  assert.match(reportHtml, /34\.80 kWh/);
  assert.match(reportHtml, /id="cluster-svg-c_util"/);
  assert.match(reportHtml, /id="cluster-svg-c_mem"/);
  assert.match(reportHtml, /id="cluster-svg-c_power"/);
  assert.match(reportHtml, /alice/);
  assert.match(reportHtml, /14\.00 卡时/);
  assert.match(reportHtml, /闲置 &lt;10%/);

  // Switch sort to prioritize idle machines -> srv-idle appears before srv-a
  ctx.setClusterHostSort('util_asc');
  const sortedHtml = getElementById('cluster-chart').innerHTML;
  assert.ok(sortedHtml.indexOf('srv-idle') < sortedHtml.indexOf('NVIDIA A100'));

  // Event timeline unread badge & rendering
  const events = [
    {id: 2, timestamp: 2000, event_type: 'gpu_hang', alias: 'srv-a', severity: 'warning', title: 'GPU 0 疑似卡死', message: '连续 25 分钟 0% 利用率', pushed: false},
    {id: 1, timestamp: 900, event_type: 'host_recover', alias: 'srv-idle', severity: 'success', title: '恢复上线', message: 'SSH 连接恢复', pushed: true},
  ];
  ctx.updateUnreadEventsBadge(events);
  // Only id=2 (timestamp 2000 > seen 1000) is unread!
  assert.equal(getElementById('events-unread-badge').textContent, '1');
  assert.equal(getElementById('events-unread-badge').style.display, 'inline-flex');

  ctx.renderEventsTimeline({events});
  const evHtml = getElementById('events-body').innerHTML;
  assert.match(evHtml, /GPU 0 疑似卡死/);
  assert.match(evHtml, /sev-warning/);
  assert.match(evHtml, /本地记录/);
  assert.match(evHtml, /已推送通知/);
});
