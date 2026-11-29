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
