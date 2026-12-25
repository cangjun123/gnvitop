// Run with: node --test tests/test_history_dashboard.js (no npm dependencies).
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');

const staticDir = path.join(__dirname, '../gnvitop/static');
const jsModules = ['core.js', 'manager.js', 'cluster.js', 'history.js', 'cards.js'];
jsModules.forEach(file => {
  const code = fs.readFileSync(path.join(staticDir, file), 'utf8');
  new vm.Script(code, {filename: file}); // Check syntax of every modular JS file.
});
const historyScript = fs.readFileSync(path.join(staticDir, 'history.js'), 'utf8');

function dashboard(fetch = () => {}) {
  const elements = new Map();
  const getElementById = id => {
    if (!elements.has(id)) {
      elements.set(id, {
        innerHTML: '',
        style: {},
        attrs: {},
        setAttribute(k, v) { this.attrs[k] = v; },
        getBoundingClientRect: () => ({left: 0, top: 0, width: 560, height: 185}),
        classList: {remove() {}, add() {}, toggle() {}, contains: () => false},
      });
    }
    return elements.get(id);
  };
  const context = vm.createContext({
    document: {getElementById}, fetch, AbortController,
    historyRange: '1h', historyHost: 'host-a', historyRequest: null, escapeHtml: value => value,
  });
  vm.runInContext(historyScript, context);
  return {context, getElementById};
}

test('missing data is absent, while real zeros remain valid', () => {
  const {context} = dashboard();
  assert.equal(context.historySeries([{cpu_pct: null, gpu_temperatures_c: {0: null, 1: -1}}]).length, 0);
  assert.equal(context.historySeries([{cpu_pct: 0}])[0].key, 'cpu_pct');
  assert.equal(context.historySeries([{gpu_util_avg: 50}]).length, 1);
  assert.equal(context.historyValue({gpu_temperatures_c: {0: 0}}, 'gpu_temp:0'), 0);
});

test('temperature uses Celsius and its own dedicated panel scale, with gaps for missing samples', () => {
  const {context, getElementById} = dashboard();
  context.renderHistory({points: [
    {timestamp: 1, cpu_pct: 25, gpu_temperatures_c: {0: 90, 2: 120}},
    {timestamp: 2, cpu_pct: null, gpu_temperatures_c: {0: null}},
    {timestamp: 3, cpu_pct: 50, gpu_temperatures_c: {2: 120, 0: 90}},
  ]});
  const html = getElementById('history-chart').innerHTML;
  // Separate SVG panels for GPU temperature vs Host System Resources!
  assert.match(html, /id="history-svg-gpu_temp"/);
  assert.match(html, /id="history-svg-system"/);
  assert.match(html, /GPU 0 温度: 90\.0°C/);
  assert.match(html, /GPU 2 温度: 120\.0°C/);
  assert.doesNotMatch(html, /平均温度|最高温度/);
  assert.match(html, /CPU: 50\.0%/);
  assert.match(html, />120<\/text>/);
  assert.match(html, /cy="51\.8"/); // 90°C is 75% of the 120°C dedicated temperature panel (16 + 0.25 * 143 = 51.75).
  assert.doesNotMatch(html, /<polyline/); // Missing readings split the line into discrete points.
  context.renderHistory({points: [{timestamp: 1, cpu_pct: null}]});
  assert.match(getElementById('history-chart').innerHTML, /未记录/);
});

test('multi-panel separation, GPU single-card filter, power/fan sensors, and user Gantt sessions work cleanly', () => {
  const {context, getElementById} = dashboard();
  const data = {
    host: 'gpu-box',
    points: [
      {
        timestamp: 1000,
        gpu_utils_pct: {0: 95, 1: 10},
        gpu_mem_used_mb: {0: 20480, 1: 2048},
        gpu_mem_total_mb: {0: 24576, 1: 24576},
        gpu_temperatures_c: {0: 72, 1: 41},
        gpu_power_w: {0: 340, 1: 55},
        gpu_fan_pct: {0: 78, 1: 30},
        cpu_pct: 35,
      },
      {
        timestamp: 2800,
        gpu_utils_pct: {0: 98, 1: 12},
        gpu_mem_used_mb: {0: 22528, 1: 2048},
        gpu_mem_total_mb: {0: 24576, 1: 24576},
        gpu_temperatures_c: {0: 75, 1: 42},
        gpu_power_w: {0: 360, 1: 58},
        gpu_fan_pct: {0: 82, 1: 30},
        cpu_pct: 40,
      },
    ],
    // Two overlapping worker PIDs of alice on GPU 0 over [1000, 2800] (0.5h) -> must deduplicate to 0.5 GPU-h, not 1.0!
    sessions: [
      {gpu_index: 0, pid: 1001, user: 'alice', command: 'torchrun train.py --rank 0', first_seen: 1000, last_seen: 2800, peak_mem_mb: 22528},
      {gpu_index: 0, pid: 1002, user: 'alice', command: 'torchrun train.py --rank 0_worker', first_seen: 1100, last_seen: 2700, peak_mem_mb: 1024},
      {gpu_index: 1, pid: 2001, user: 'bob', command: 'python serve_vllm.py', first_seen: 1000, last_seen: 2800, peak_mem_mb: 8192},
    ],
  };

  context.renderHistory(data);
  const fullHtml = getElementById('history-chart').innerHTML;
  // All 6 physical coordinate panels exist independently
  assert.match(fullHtml, /id="history-svg-gpu_util"/);
  assert.match(fullHtml, /id="history-svg-gpu_mem"/);
  assert.match(fullHtml, /id="history-svg-gpu_temp"/);
  assert.match(fullHtml, /id="history-svg-gpu_power"/);
  assert.match(fullHtml, /id="history-svg-gpu_fan"/);
  assert.match(fullHtml, /id="history-svg-system"/);
  // Deduplicated GPU-hours: alice 0.5h + bob 0.5h = 1.0 total GPU-h
  assert.match(fullHtml, /alice · 0\.5 卡时/);
  assert.match(fullHtml, /bob · 0\.5 卡时/);
  assert.match(fullHtml, /torchrun train\.py/);
  assert.match(fullHtml, /serve_vllm\.py/);

  // Focus on GPU 1 only -> hides GPU 0 series and alice's GPU 0 process!
  context.setHistoryGpuFilter('1');
  const gpu1Html = getElementById('history-chart').innerHTML;
  assert.match(gpu1Html, /GPU 1 功率: 58 W/);
  assert.doesNotMatch(gpu1Html, /GPU 0 功率:/);
  assert.doesNotMatch(gpu1Html, /torchrun train\.py/);
  assert.match(gpu1Html, /serve_vllm\.py/);

  // Reset filter for subsequent tests
  context.setHistoryGpuFilter('all');
});

test('touch finger-scrubbing event updates synchronized crosshair across panels and inspector bar', () => {
  const {context, getElementById} = dashboard();
  context.renderHistory({
    host: 'touch-box',
    points: [
      {timestamp: 1000, gpu_utils_pct: {0: 20}, gpu_power_w: {0: 110}, gpu_power_total_w: 110, gpu_users: {0: [{u: 'alice', m: 8192, c: 'train.py'}]}},
      {timestamp: 2000, gpu_utils_pct: {0: 92}, gpu_power_w: {0: 310}, gpu_power_total_w: 310, gpu_users: {0: [{u: 'bob', m: 16384, c: 'sft.py'}]}},
    ],
  });

  // Mock SVG identity CTM on gpu_util SVG so touch clientX maps directly to svgX
  const svgEl = getElementById('history-svg-gpu_util');
  svgEl.getScreenCTM = () => ({inverse: () => ({})});
  svgEl.createSVGPoint = () => ({
    x: 0,
    y: 0,
    matrixTransform() { return {x: this.x, y: this.y}; },
  });

  const hitEl = getElementById('history-hit-gpu_util');
  assert.equal(typeof hitEl.ontouchstart, 'function');
  assert.equal(typeof hitEl.ontouchmove, 'function');

  // Touch near right edge (x = 540 -> timestamp 2000, bob's sft.py @ 310W)
  hitEl.ontouchmove({touches: [{clientX: 540, clientY: 80}]});
  assert.equal(getElementById('history-hover-group-gpu_util').style.opacity, '1');
  assert.equal(getElementById('history-hover-group-gpu_power').style.opacity, '1');
  assert.match(getElementById('history-inspector-bar').innerHTML, /310W/);
  assert.match(getElementById('history-inspector-bar').innerHTML, /bob\(sft\.py\)/);
});

test('each GPU has a stable color and numeric order even when cards appear or disappear', () => {
  const {context, getElementById} = dashboard();
  const points = [
    {timestamp: 1, gpu_temperatures_c: {10: 80, 2: 60}},
    {timestamp: 2, gpu_temperatures_c: {0: 50, 10: 81}},
  ];
  const defs = context.historySeries(points);
  assert.deepEqual(Array.from(defs, def => def.label), ['GPU 0 温度', 'GPU 2 温度', 'GPU 10 温度']);
  assert.equal(new Set(defs.map(def => def.color)).size, 3);
  const onlyGpu10 = context.historySeries([{gpu_temperatures_c: {10: 82}}]);
  assert.equal(onlyGpu10[0].color, defs[2].color);
  context.renderHistory({points});
  assert.match(getElementById('history-chart').innerHTML, /GPU 2 温度: N\/A/);
  assert.equal(context.historySeries([{gpu_temperatures_c: {'<script>': 90}}]).length, 0);
});

test('legacy aggregate data never becomes a per-GPU reading', () => {
  const {context, getElementById} = dashboard();
  const old = {timestamp: 1, gpu_temp_avg_c: 60, gpu_temp_max_c: 70};
  context.renderHistory({points: [old]});
  assert.match(getElementById('history-chart').innerHTML, /平均温度（旧记录）/);
  context.renderHistory({points: [old, {timestamp: 2, gpu_temperatures_c: {0: 55, 1: 65}}]});
  const html = getElementById('history-chart').innerHTML;
  assert.match(html, /GPU 0 温度: 55\.0°C/);
  assert.doesNotMatch(html, /平均温度|最高温度|<polyline/);
});

test('a late response cannot replace a newer range or reopen a closed chart', async () => {
  const pending = [];
  const {context, getElementById} = dashboard((url, options) => new Promise(resolve => pending.push({url, options, resolve})));
  const first = context.loadHistory('host-a');
  context.historyRange = '7d';
  const second = context.loadHistory('host-b');
  assert.equal(pending[0].options.signal.aborted, true);
  assert.match(pending[1].url, /host=host-b&range=7d/);
  pending[1].resolve({ok: true, json: async () => ({points: [{timestamp: 2, gpu_temperatures_c: {0: 72}}]})});
  await second;
  const html = getElementById('history-chart').innerHTML;
  pending[0].resolve({ok: true, json: async () => ({points: []})});
  await first;
  assert.equal(getElementById('history-chart').innerHTML, html);
  const third = context.loadHistory('host-c');
  context.closeHistory();
  assert.equal(pending[2].options.signal.aborted, true);
  pending[2].resolve({ok: true, json: async () => ({points: [{timestamp: 3, cpu_pct: 42}]})});
  await third;
  assert.doesNotMatch(getElementById('history-chart').innerHTML, /CPU: 42/);
});
