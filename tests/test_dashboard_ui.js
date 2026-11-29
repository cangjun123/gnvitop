// Run with: node --test tests/test_dashboard_ui.js
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');

const source = fs.readFileSync(path.join(__dirname, '../gnvitop/dashboard.py'), 'utf8');

test('all embedded dashboard scripts have valid JavaScript syntax', () => {
  const scripts = [...source.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
  assert.ok(scripts.length >= 2);
  scripts.forEach(code => new vm.Script(code));
});

test('host card header does not collapse on general header click, only via dedicated collapse button', () => {
  assert.doesNotMatch(source, /class="host-header"[^>]*onclick=/);
  assert.match(source, /class="icon-btn collapse-btn"[^>]*onclick="toggleCollapse\(/);
});

test('wide management center replaces narrow 380px drawer and exposes all 4 workspaces', () => {
  assert.match(source, /class="manager-modal"/);
  assert.match(source, /id="pane-servers"/);
  assert.match(source, /id="pane-agent"/);
  assert.match(source, /id="pane-notify"/);
  assert.match(source, /id="pane-general"/);
  assert.match(source, /id="ui-dialog-overlay"/);
});

test('GPU preset selection and toggle logic handles null (all) and explicit index arrays cleanly', () => {
  const scripts = [...source.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
  const mainScript = scripts[scripts.length - 1];

  // Extract pure state helpers around preset & GPU selection
  const start = mainScript.indexOf('function getActivePresetObj()');
  const end = mainScript.indexOf('function pickOnlyIdleGpusForHost(');
  const snippet = mainScript.slice(start, end);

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

test('Phase 2 UI exposes SSH mesh workspace, quick SSH importer modal, and GPU hang badge', () => {
  assert.match(source, /id="pane-mesh"/);
  assert.match(source, /id="quick-ssh-overlay"/);
  assert.match(source, /class="gpu-hang-tag"/);
});

test('parseQuickSshCommand and formatElapsedCompact parse rental SSH commands and process runtimes accurately', () => {
  const scripts = [...source.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
  const mainScript = scripts[scripts.length - 1];

  const sshStart = mainScript.indexOf('function parseQuickSshCommand(raw)');
  const sshEnd = mainScript.indexOf('function setQuickSshDurationHours(');
  const durStart = mainScript.indexOf('function formatElapsedCompact(secs)');
  const durEnd = mainScript.indexOf('function renderProcessUsers(');

  const ctx = vm.createContext({
    URL,
    serverConfigs: [{alias: 'autodl-42819'}],
  });
  vm.runInContext(mainScript.slice(sshStart, sshEnd) + '\n' + mainScript.slice(durStart, durEnd), ctx);

  // AutoDL style with collision auto-dedupe
  const p1 = ctx.parseQuickSshCommand('ssh -p 42819 root@connect.westb.seetacloud.com');
  assert.equal(p1.hostname, 'connect.westb.seetacloud.com');
  assert.equal(p1.user, 'root');
  assert.equal(p1.port, 42819);
  assert.equal(p1.suggestedAlias, 'autodl-42819-2');

  // Compact -p, identity file -i, and ProxyJump -J
  const p2 = ctx.parseQuickSshCommand('ssh -p22022 -i ~/.ssh/id_ed25519 -J gw-b1 alice@192.168.2.55');
  assert.equal(p2.hostname, '192.168.2.55');
  assert.equal(p2.user, 'alice');
  assert.equal(p2.port, 22022);
  assert.equal(p2.identity_file, '~/.ssh/id_ed25519');
  assert.equal(p2.proxy_jump, 'gw-b1');
  assert.equal(p2.suggestedAlias, 'srv-55-22022');

  // ssh:// URL form
  const p3 = ctx.parseQuickSshCommand('ssh://ubuntu@gpu-box.lab.local:6022');
  assert.equal(p3.hostname, 'gpu-box.lab.local');
  assert.equal(p3.user, 'ubuntu');
  assert.equal(p3.port, 6022);
  assert.equal(p3.suggestedAlias, 'gpu-box-6022');

  // Compact elapsed duration formatting
  assert.equal(ctx.formatElapsedCompact(45), '45s');
  assert.equal(ctx.formatElapsedCompact(1080), '18m');
  assert.equal(ctx.formatElapsedCompact(3 * 3600 + 12 * 60), '3h12m');
  assert.equal(ctx.formatElapsedCompact(2 * 86400 + 4 * 3600), '2d4h');
});
