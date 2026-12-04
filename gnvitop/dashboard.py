"""Embedded dashboard HTML."""

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>gnvitop — {{GNVITOP_HOST_INFO}}</title>
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Cdefs%3E%3ClinearGradient id='g' x1='0' y1='0' x2='1' y2='1'%3E%3Cstop offset='0%25' stop-color='%2338bdf8'/%3E%3Cstop offset='100%25' stop-color='%23a78bfa'/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect x='4' y='4' width='56' height='56' rx='16' fill='url(%23g)'/%3E%3Cpath d='M12 34 L22 34 L27 18 L33 46 L38 28 L43 34 L52 34' fill='none' stroke='white' stroke-width='4' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E">
<script>
  try {
    if (localStorage.getItem('gnvitop-theme') === 'light') {
      document.documentElement.classList.add('theme-light');
    }
  } catch (e) {}
</script>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }

  :root {
    color-scheme: dark;
    --bg: #0f172a;
    --surface: #1e293b;
    --surface-elevated: #243247;
    --surface-muted: #0f172a;
    --input-bg: #0f172a;
    --border: #334155;
    --border-hover: #475569;
    --accent: #3b82f6;
    --accent-hover: #2563eb;
    --accent-soft: rgba(59, 130, 246, 0.14);
    --text: #e2e8f0;
    --text-strong: #f8fafc;
    --text-muted: #cbd5e1;
    --text-subtle: #94a3b8;
    --icon-muted: #94a3b8;
    --hover-soft: rgba(255,255,255,0.04);
    --shadow-card: 0 8px 24px rgba(0,0,0,0.3);
    --shadow-tooltip: 0 4px 16px rgba(0,0,0,0.5);
    --shadow-popover: 0 18px 48px rgba(0,0,0,0.55);
    --success-bg: #052e16;
    --success-text: #4ade80;
    --warning-bg: #422006;
    --warning-text: #facc15;
    --error-bg: #450a0a;
    --error-text: #f87171;
    --tpu-bg: #2e1065;
    --tpu-text: #a78bfa;
    --local-bg: #172554;
    --local-text: #60a5fa;
    --refresh-pulse-bg: #1e3a5f;
  }

  html.theme-light {
    color-scheme: light;
    --bg: #eef2f7;
    --surface: #ffffff;
    --surface-elevated: #f8fafc;
    --surface-muted: #f1f5f9;
    --input-bg: #f8fafc;
    --border: #d5dee9;
    --border-hover: #94a3b8;
    --accent: #2563eb;
    --accent-hover: #1d4ed8;
    --accent-soft: rgba(37, 99, 235, 0.10);
    --text: #334155;
    --text-strong: #0f172a;
    --text-muted: #475569;
    --text-subtle: #64748b;
    --icon-muted: #64748b;
    --hover-soft: rgba(15,23,42,0.04);
    --shadow-card: 0 8px 22px rgba(15,23,42,0.08);
    --shadow-tooltip: 0 10px 26px rgba(15,23,42,0.16);
    --shadow-popover: 0 20px 50px rgba(15,23,42,0.20);
    --success-bg: #dcfce7;
    --success-text: #15803d;
    --warning-bg: #fef3c7;
    --warning-text: #a16207;
    --error-bg: #fee2e2;
    --error-text: #b91c1c;
    --tpu-bg: #ede9fe;
    --tpu-text: #7c3aed;
    --local-bg: #dbeafe;
    --local-text: #2563eb;
    --refresh-pulse-bg: #dbeafe;
  }

  body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    min-height: 100vh;
    padding: 22px 26px;
    transition: background 0.2s, color 0.2s;
  }

  /* ── Top Header ── */
  .header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 20px;
    flex-wrap: wrap;
  }

  .header h1 {
    font-size: 26px;
    font-weight: 700;
    color: var(--text-strong);
    letter-spacing: -0.5px;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }

  .header-host-sub {
    font-size: 13px;
    font-weight: 500;
    color: var(--text-subtle);
    background: var(--surface);
    border: 1px solid var(--border);
    padding: 3px 10px;
    border-radius: 999px;
  }

  .header-right {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }

  .status-text {
    font-size: 12px;
    color: var(--text-subtle);
    margin-right: 4px;
  }

  .btn-header {
    height: 34px;
    padding: 0 13px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    border-radius: 8px;
    cursor: pointer;
    font-size: 13px;
    font-weight: 500;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: all 0.18s;
    white-space: nowrap;
  }
  .btn-header:hover {
    background: var(--hover-soft);
    border-color: var(--border-hover);
    color: var(--text-strong);
  }
  .btn-header:disabled { opacity: 0.5; cursor: not-allowed; }

  .btn-agent-studio {
    background: var(--accent-soft);
    border-color: rgba(59, 130, 246, 0.45);
    color: var(--local-text);
    font-weight: 600;
  }
  .btn-agent-studio:hover {
    background: var(--accent);
    border-color: var(--accent);
    color: #fff;
  }

  @keyframes refreshPulse {
    0%   { box-shadow: 0 0 0 0 rgba(96,165,250,0.5); }
    50%  { box-shadow: 0 0 0 6px rgba(96,165,250,0); background: var(--refresh-pulse-bg); border-color: var(--local-text); }
    100% { box-shadow: 0 0 0 0 rgba(96,165,250,0); }
  }
  .btn-refresh.refreshing { animation: refreshPulse 0.8s ease; }

  .mode-toggle, .theme-toggle {
    display: inline-flex;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
    height: 34px;
  }
  .mode-toggle button, .theme-toggle button {
    padding: 0 11px;
    border: none;
    background: transparent;
    color: var(--text-subtle);
    cursor: pointer;
    transition: all 0.18s;
    font-size: 12px;
    font-weight: 500;
    white-space: nowrap;
  }
  .mode-toggle button:hover, .theme-toggle button:hover { color: var(--text); background: var(--hover-soft); }
  .mode-toggle button.active, .theme-toggle button.active { background: var(--accent-soft); color: var(--local-text); font-weight: 600; }

  body.notify-off .global-watch-btn,
  body.notify-off .watch-btn { display: none; }

  /* ── Summary Bar & Filter Bar ── */
  .summary-bar {
    display: flex;
    gap: 14px;
    margin-bottom: 12px;
    flex-wrap: wrap;
  }

  .summary-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px 20px;
    min-width: 155px;
    flex: 1;
  }
  .summary-card .label {
    font-size: 11px;
    color: var(--text-subtle);
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-bottom: 4px;
    font-weight: 600;
  }
  .summary-card .value {
    font-size: 26px;
    font-weight: 700;
  }

  .filter-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 16px;
    flex-wrap: wrap;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 8px 12px;
  }
  .zone-pills {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .zone-pill {
    border: 1px solid transparent;
    background: transparent;
    color: var(--text-muted);
    font-size: 12px;
    font-weight: 500;
    padding: 5px 11px;
    border-radius: 999px;
    cursor: pointer;
    transition: all 0.15s;
  }
  .zone-pill:hover { background: var(--hover-soft); color: var(--text-strong); }
  .zone-pill.active {
    background: var(--accent-soft);
    border-color: rgba(59, 130, 246, 0.4);
    color: var(--local-text);
    font-weight: 600;
  }
  .zone-pill .pill-count {
    font-size: 11px;
    opacity: 0.75;
    margin-left: 3px;
  }

  .filter-right {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .search-input {
    background: var(--input-bg);
    border: 1px solid var(--border);
    border-radius: 7px;
    color: var(--text);
    padding: 5px 10px;
    font-size: 12px;
    width: 210px;
    outline: none;
    transition: border-color 0.18s;
  }
  .search-input:focus { border-color: var(--accent); }
  .btn-tiny {
    border: 1px solid var(--border);
    background: var(--surface-muted);
    color: var(--text-muted);
    border-radius: 6px;
    padding: 4px 9px;
    font-size: 12px;
    cursor: pointer;
    transition: all 0.15s;
  }
  .btn-tiny:hover { color: var(--text-strong); border-color: var(--border-hover); }

  /* ── Host Grid & Cards ── */
  .host-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(380px, 1fr));
    gap: 16px;
  }

  .host-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
    transition: border-color 0.2s, box-shadow 0.2s;
  }
  .host-card:hover {
    border-color: var(--border-hover);
    box-shadow: var(--shadow-card);
  }
  .host-card.dragging { opacity: 0.4; cursor: grabbing; }
  .host-card.drag-over { outline: 2px dashed #60a5fa; outline-offset: 2px; }

  .host-card.status-ok { border-left: 3px solid #22c55e; }
  .host-card.status-connecting { border-left: 3px solid #38bdf8; }
  .host-card.status-no_gpu { border-left: 3px solid #eab308; }
  .host-card.status-error { border-left: 3px solid #ef4444; }
  .host-card.is-local { border-left: 3px solid #60a5fa; }
  .host-card.is-tpu { border-left: 3px solid #a78bfa; }

  .host-header {
    padding: 14px 18px;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
    border-bottom: 1px solid var(--border);
  }

  .host-header-left {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    min-width: 0;
    flex: 1;
  }

  .drag-handle {
    cursor: grab;
    color: var(--icon-muted);
    font-size: 14px;
    padding: 2px 4px;
    user-select: none;
    line-height: 1.3;
    flex-shrink: 0;
  }
  .drag-handle:hover { color: var(--text); }
  .drag-handle:active { cursor: grabbing; }

  .host-title-row {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }

  .host-name {
    font-size: 15px;
    font-weight: 700;
    color: var(--text-strong);
  }

  .meta-tag {
    font-size: 11px;
    padding: 1px 7px;
    border-radius: 999px;
    font-weight: 500;
    border: 1px solid var(--border);
    background: var(--surface-muted);
    color: var(--text-muted);
    white-space: nowrap;
  }
  .meta-tag.ephemeral-ok {
    background: var(--warning-bg);
    color: var(--warning-text);
    border-color: rgba(250, 204, 21, 0.35);
  }
  .meta-tag.ephemeral-expired {
    background: var(--error-bg);
    color: var(--error-text);
    border-color: rgba(248, 113, 113, 0.4);
  }

  .host-info {
    font-size: 12px;
    color: var(--text-subtle);
    margin-top: 2px;
    word-break: break-all;
  }

  .host-header-right {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
  }

  .icon-btn {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    color: var(--icon-muted);
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 26px;
    font-size: 13px;
    transition: all 0.16s;
  }
  .icon-btn:hover {
    color: var(--text-strong);
    background: var(--hover-soft);
    border-color: var(--border);
  }
  .icon-btn svg { width: 15px; height: 15px; }

  .collapse-arrow {
    font-size: 11px;
    transition: transform 0.2s;
    display: inline-block;
  }
  .host-card.collapsed .collapse-arrow { transform: rotate(-90deg); }
  .host-card.collapsed .host-body { display: none; }
  .host-card.collapsed .host-header { border-bottom: none; }

  .status-badge {
    font-size: 11px;
    padding: 3px 9px;
    border-radius: 12px;
    font-weight: 600;
    letter-spacing: 0.2px;
    white-space: nowrap;
  }
  .badge-ok { background: var(--success-bg); color: var(--success-text); }
  .badge-connecting { background: var(--local-bg); color: var(--local-text); }
  .badge-no_gpu { background: var(--warning-bg); color: var(--warning-text); }
  .badge-error { background: var(--error-bg); color: var(--error-text); }
  .badge-tpu { background: var(--tpu-bg); color: var(--tpu-text); }
  .badge-local { background: var(--local-bg); color: var(--local-text); }

  .host-body { padding: 14px 18px; }

  .connecting-msg {
    display: flex;
    align-items: center;
    gap: 10px;
    color: var(--local-text);
    font-size: 13px;
    padding: 12px 0;
  }
  .mini-spinner {
    width: 15px;
    height: 15px;
    border: 2px solid var(--border);
    border-top-color: var(--local-text);
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
    flex-shrink: 0;
  }

  .error-msg { color: var(--error-text); font-size: 13px; padding: 8px 0; }
  .no-gpu-msg { color: var(--warning-text); font-size: 13px; padding: 8px 0; }

  .gpu-item { padding: 11px 0; }
  .gpu-item + .gpu-item { border-top: 1px solid var(--border); }
  .gpu-item.gpu-locked { opacity: 0.78; }

  .gpu-lock-tag {
    font-size: 10px;
    padding: 1px 6px;
    border-radius: 4px;
    background: var(--surface-muted);
    border: 1px solid var(--border);
    color: var(--text-subtle);
    margin-left: 6px;
    font-weight: 500;
  }
  .gpu-hang-tag {
    font-size: 10.5px;
    padding: 1px 7px;
    border-radius: 5px;
    background: var(--warning-bg);
    border: 1px solid rgba(250, 204, 21, 0.45);
    color: var(--warning-text);
    margin-left: 6px;
    font-weight: 600;
    cursor: help;
  }

  .system-panel {
    padding: 10px 0 12px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 4px;
  }
  .system-title {
    font-size: 12px;
    font-weight: 700;
    color: var(--text-muted);
    margin-bottom: 8px;
  }
  .system-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
  }
  .system-metric {
    background: var(--surface-muted);
    border-radius: 7px;
    padding: 8px 9px;
  }
  .system-metric-name {
    color: var(--text-subtle);
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    margin-bottom: 3px;
  }
  .system-metric-value {
    color: var(--text);
    font-size: 14px;
    font-weight: 700;
  }
  .system-metric-sub {
    color: var(--text-subtle);
    font-size: 11px;
    margin-top: 2px;
  }

  .gpu-title {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
  }
  .gpu-name { font-size: 13.5px; font-weight: 600; color: var(--text); }
  .gpu-temp {
    font-size: 11.5px;
    padding: 2px 7px;
    border-radius: 6px;
    font-weight: 600;
  }
  .temp-cool { background: var(--success-bg); color: var(--success-text); }
  .temp-warm { background: var(--warning-bg); color: var(--warning-text); }
  .temp-hot { background: var(--error-bg); color: var(--error-text); }

  .bar-container { margin-bottom: 7px; }
  .bar-label {
    display: flex;
    justify-content: space-between;
    font-size: 11.5px;
    color: var(--text-muted);
    margin-bottom: 3px;
  }
  .bar-track {
    height: 7px;
    background: var(--surface-muted);
    border-radius: 4px;
    overflow: hidden;
  }
  .bar-fill {
    height: 100%;
    border-radius: 4px;
    transition: width 0.4s ease;
  }
  .bar-fill.usage-low { background: linear-gradient(90deg, #22c55e, #4ade80); }
  .bar-fill.usage-mid { background: linear-gradient(90deg, #eab308, #facc15); }
  .bar-fill.usage-high { background: linear-gradient(90deg, #ef4444, #f87171); }

  .gpu-stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(72px, 1fr));
    gap: 8px;
    margin-top: 8px;
  }
  .stat {
    text-align: center;
    background: var(--surface-muted);
    border-radius: 6px;
    padding: 7px;
  }
  .stat .stat-value { font-size: 15px; font-weight: 700; color: var(--text); }
  .stat .stat-label { font-size: 10px; color: var(--text-subtle); margin-top: 2px; }

  .gpu-users { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 7px; }
  .user-tag {
    font-size: 11px;
    padding: 2px 7px;
    border-radius: 4px;
    background: var(--border);
    color: var(--text-muted);
    font-family: monospace;
  }
  .user-tag.current-user {
    background: var(--local-bg);
    color: var(--local-text);
    font-weight: 700;
    border: 1px solid #3b82f6;
  }
  .user-mem { color: var(--text-subtle); font-size: 10px; margin-left: 3px; }

  .collapsed-info {
    font-size: 11.5px;
    color: var(--text-subtle);
    margin-top: 3px;
  }

  /* Compact mode */
  body.compact .summary-bar { display: none; }
  body.compact .host-grid { grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 12px; }
  body.compact .host-header { padding: 11px 14px; }
  body.compact .host-info { display: none; }
  body.compact .host-body { padding: 11px 14px; }

  /* Watch bell */
  .watch-btn, .global-watch-btn {
    background: transparent;
    border: none;
    cursor: pointer;
    font-size: 14px;
    padding: 2px 4px;
    color: var(--icon-muted);
    transition: color 0.2s;
    line-height: 1;
    position: relative;
  }
  .watch-btn:hover, .global-watch-btn:hover { color: var(--text); }
  .watch-btn.watching, .global-watch-btn.watching { color: var(--warning-text); }
  .watch-btn .watch-tooltip {
    display: none;
    position: absolute;
    right: 0;
    top: calc(100% + 6px);
    background: var(--surface-muted);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
    color: var(--text);
    white-space: nowrap;
    z-index: 100;
    pointer-events: none;
    box-shadow: var(--shadow-popover);
    min-width: 160px;
  }
  .watch-btn:hover .watch-tooltip { display: block; }

  .loading { text-align: center; padding: 70px 20px; color: var(--text-muted); font-size: 15px; }
  .spinner {
    display: inline-block;
    width: 28px;
    height: 28px;
    border: 3px solid var(--border);
    border-top-color: var(--local-text);
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
    margin-bottom: 12px;
  }
  @keyframes spin { to { transform: rotate(360deg); } }

  .host-card.first-render { animation: fadeSlideIn 0.25s ease; }
  @keyframes fadeSlideIn {
    from { opacity: 0; transform: translateY(6px); }
    to { opacity: 1; transform: translateY(0); }
  }

  /* Folded section divider */
  .folded-divider {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 26px 0 14px;
  }
  .folded-divider::before, .folded-divider::after {
    content: '';
    flex: 1;
    height: 1px;
    background: var(--border);
  }
  .folded-label {
    font-size: 11px;
    font-weight: 600;
    color: var(--text-subtle);
    letter-spacing: 0.6px;
    white-space: nowrap;
  }

  /* iOS-style toggle switch */
  .toggle-switch {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    cursor: pointer;
    font-size: 13px;
    color: var(--text-muted);
    user-select: none;
  }
  .toggle-switch:hover { color: var(--text-strong); }
  .toggle-switch input { display: none; }
  .toggle-knob {
    width: 32px;
    height: 18px;
    background: var(--border);
    border-radius: 9px;
    position: relative;
    transition: background 0.2s;
    flex-shrink: 0;
  }
  .toggle-knob::after {
    content: '';
    position: absolute;
    width: 14px;
    height: 14px;
    background: #fff;
    border-radius: 50%;
    top: 2px;
    left: 2px;
    transition: transform 0.2s;
  }
  .toggle-switch input:checked ~ .toggle-knob { background: var(--accent); }
  .toggle-switch input:checked ~ .toggle-knob::after { transform: translateX(14px); }
  .toggle-switch input:checked ~ .toggle-label { color: var(--text-strong); }

  /* Universal tooltip */
  #ui-tooltip {
    position: fixed;
    background: var(--surface-muted);
    border: 1px solid var(--border-hover);
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
    color: var(--text);
    pointer-events: none;
    z-index: 9999;
    max-width: 460px;
    line-height: 1.5;
    white-space: pre-line;
    word-break: break-word;
    box-shadow: var(--shadow-tooltip);
    opacity: 0;
    transition: opacity 0.14s ease;
  }
  #ui-tooltip.visible { opacity: 1; }

  /* In-page custom modal for prompt/confirm inside embedded WebViews */
  .ui-dialog-overlay {
    position: fixed;
    inset: 0;
    background: rgba(2, 6, 23, 0.65);
    backdrop-filter: blur(4px);
    z-index: 9200;
    display: none;
    align-items: center;
    justify-content: center;
    padding: 16px;
  }
  .ui-dialog-overlay.open { display: flex; }
  .ui-dialog-box {
    width: min(420px, 94vw);
    background: var(--surface);
    border: 1px solid var(--border-hover);
    border-radius: 14px;
    padding: 18px 20px;
    box-shadow: var(--shadow-popover);
  }
  .ui-dialog-title {
    font-size: 15px;
    font-weight: 700;
    color: var(--text-strong);
    margin-bottom: 10px;
    line-height: 1.45;
  }
  .ui-dialog-actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 16px;
  }

  /* Toast banner */
  #ui-toast {
    position: fixed;
    bottom: 22px;
    right: 22px;
    background: var(--surface-elevated);
    border: 1px solid var(--border-hover);
    color: var(--text-strong);
    padding: 10px 16px;
    border-radius: 10px;
    font-size: 13px;
    box-shadow: var(--shadow-popover);
    z-index: 9500;
    opacity: 0;
    transform: translateY(10px);
    pointer-events: none;
    transition: opacity 0.2s, transform 0.2s;
  }
  #ui-toast.show { opacity: 1; transform: translateY(0); }

  /* ── Wide Management Center Modal ── */
  .manager-overlay {
    position: fixed;
    inset: 0;
    background: rgba(2, 6, 23, 0.72);
    backdrop-filter: blur(6px);
    z-index: 3000;
    display: none;
    align-items: center;
    justify-content: center;
    padding: 18px;
  }
  .manager-overlay.open { display: flex; }

  .manager-modal {
    width: min(1220px, 96vw);
    height: min(88vh, 880px);
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 16px;
    box-shadow: var(--shadow-popover);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }

  .manager-topbar {
    padding: 14px 20px;
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    background: var(--surface-elevated);
    flex-shrink: 0;
  }
  .manager-brand {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .manager-title { font-size: 17px; font-weight: 700; color: var(--text-strong); }
  .manager-subtitle { font-size: 12px; color: var(--text-subtle); }
  .manager-top-actions { display: flex; align-items: center; gap: 10px; }

  .btn-primary {
    background: var(--accent);
    border: 1px solid var(--accent);
    color: #fff;
    padding: 7px 15px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.15s;
    white-space: nowrap;
  }
  .btn-primary:hover { background: var(--accent-hover); }
  .btn-primary:disabled { opacity: 0.55; cursor: not-allowed; }

  .btn-secondary {
    background: var(--surface-muted);
    border: 1px solid var(--border);
    color: var(--text);
    padding: 6px 12px;
    border-radius: 8px;
    font-size: 12.5px;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.15s;
    white-space: nowrap;
  }
  .btn-secondary:hover { border-color: var(--border-hover); color: var(--text-strong); }
  .btn-danger { color: var(--error-text); }
  .btn-danger:hover { border-color: var(--error-text); background: var(--error-bg); color: var(--error-text); }

  .dirty-badge {
    display: none;
    font-size: 12px;
    color: var(--warning-text);
    background: var(--warning-bg);
    padding: 3px 10px;
    border-radius: 999px;
    font-weight: 600;
  }
  .dirty-badge.visible { display: inline-block; }

  .manager-body {
    display: flex;
    flex: 1;
    min-height: 0;
    overflow: hidden;
  }

  .manager-nav {
    width: 200px;
    border-right: 1px solid var(--border);
    background: var(--surface-muted);
    padding: 14px 10px;
    display: flex;
    flex-direction: column;
    gap: 5px;
    flex-shrink: 0;
  }
  .nav-tab {
    border: 1px solid transparent;
    background: transparent;
    color: var(--text-muted);
    text-align: left;
    padding: 10px 12px;
    border-radius: 9px;
    font-size: 13.5px;
    font-weight: 500;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 9px;
    transition: all 0.15s;
  }
  .nav-tab:hover { background: var(--hover-soft); color: var(--text-strong); }
  .nav-tab.active {
    background: var(--accent-soft);
    border-color: rgba(59, 130, 246, 0.35);
    color: var(--local-text);
    font-weight: 600;
  }

  .manager-pane {
    flex: 1;
    min-width: 0;
    min-height: 0;
    display: none;
    overflow: hidden;
  }
  .manager-pane.active { display: flex; }

  /* ── Tab 1: Servers Split View ── */
  .servers-sidebar {
    width: 310px;
    border-right: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    min-height: 0;
    background: var(--surface);
    flex-shrink: 0;
  }
  .servers-sidebar-head {
    padding: 12px;
    border-bottom: 1px solid var(--border);
    display: grid;
    gap: 8px;
  }
  .servers-sidebar-btns {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }
  .servers-list-scroll {
    flex: 1;
    overflow-y: auto;
    padding: 8px;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .srv-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 9px 10px;
    border-radius: 8px;
    border: 1px solid transparent;
    cursor: pointer;
    transition: all 0.14s;
  }
  .srv-item:hover { background: var(--hover-soft); border-color: var(--border); }
  .srv-item.selected {
    background: var(--accent-soft);
    border-color: rgba(59, 130, 246, 0.45);
  }
  .srv-item.disabled-srv { opacity: 0.55; }
  .srv-item-main { min-width: 0; flex: 1; }
  .srv-item-title {
    font-size: 13px;
    font-weight: 600;
    color: var(--text-strong);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .srv-item-sub {
    font-size: 11px;
    color: var(--text-subtle);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-top: 2px;
  }

  .servers-detail {
    flex: 1;
    overflow-y: auto;
    padding: 20px 24px;
    min-width: 0;
  }
  .detail-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding-bottom: 14px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 18px;
    flex-wrap: wrap;
  }
  .detail-actions { display: flex; gap: 8px; flex-wrap: wrap; }

  .form-section {
    border: 1px solid var(--border);
    background: var(--surface-elevated);
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 16px;
  }
  .form-section-title {
    font-size: 12px;
    font-weight: 700;
    color: var(--text-strong);
    margin-bottom: 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .form-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .form-grid-3 {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
  }
  .field { display: flex; flex-direction: column; gap: 5px; }
  .field.full { grid-column: 1 / -1; }
  .field label {
    font-size: 11.5px;
    font-weight: 600;
    color: var(--text-muted);
  }
  .field-hint {
    font-size: 11px;
    color: var(--text-subtle);
    line-height: 1.4;
  }
  .f-input, .f-select, .f-textarea {
    width: 100%;
    border: 1px solid var(--border);
    border-radius: 7px;
    background: var(--input-bg);
    color: var(--text);
    padding: 7px 10px;
    font-size: 12.5px;
    outline: none;
    font-family: inherit;
  }
  .f-textarea { resize: vertical; min-height: 64px; line-height: 1.45; }
  .f-input:focus, .f-select:focus, .f-textarea:focus { border-color: var(--accent); }

  .test-banner {
    display: none;
    padding: 9px 12px;
    border-radius: 8px;
    font-size: 12.5px;
    margin-bottom: 14px;
    border: 1px solid var(--border);
  }
  .test-banner.show { display: block; }
  .test-banner.ok { background: var(--success-bg); color: var(--success-text); border-color: rgba(74, 222, 128, 0.3); }
  .test-banner.warn { background: var(--warning-bg); color: var(--warning-text); }
  .test-banner.fail { background: var(--error-bg); color: var(--error-text); border-color: rgba(248, 113, 113, 0.35); }

  /* ── Tab 2: Agent Prompt Studio ── */
  .agent-layout {
    display: flex;
    flex-direction: column;
    flex: 1;
    min-width: 0;
    min-height: 0;
  }
  .agent-preset-bar {
    padding: 12px 18px;
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    background: var(--surface);
  }
  .preset-left, .preset-right {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .agent-split {
    display: grid;
    grid-template-columns: 1.08fr 0.92fr;
    flex: 1;
    min-height: 0;
    overflow: hidden;
  }
  .agent-config-col {
    overflow-y: auto;
    padding: 16px 18px;
    border-right: 1px solid var(--border);
  }
  .agent-preview-col {
    display: flex;
    flex-direction: column;
    min-height: 0;
    background: var(--surface-muted);
  }
  .preview-head {
    padding: 10px 14px;
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
  }
  .preview-code {
    flex: 1;
    overflow: auto;
    padding: 14px 16px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12px;
    line-height: 1.55;
    color: var(--text);
    white-space: pre-wrap;
    word-break: break-word;
  }

  .zone-table {
    display: grid;
    gap: 8px;
    margin-top: 8px;
  }
  .zone-row {
    display: grid;
    grid-template-columns: 1.1fr 1.2fr 1.1fr 80px 1.2fr auto;
    gap: 6px;
    align-items: center;
  }

  .picker-host-card {
    border: 1px solid var(--border);
    background: var(--surface-elevated);
    border-radius: 10px;
    padding: 11px 13px;
    margin-bottom: 10px;
  }
  .picker-host-card.host-off { opacity: 0.55; }
  .picker-host-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
  }
  .gpu-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 9px;
  }
  .gpu-pill {
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text-muted);
    padding: 5px 10px;
    border-radius: 8px;
    font-size: 11.5px;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    transition: all 0.14s;
  }
  .gpu-pill:hover { border-color: var(--border-hover); }
  .gpu-pill.allowed {
    background: rgba(34, 197, 94, 0.12);
    border-color: rgba(34, 197, 94, 0.55);
    color: var(--text-strong);
    font-weight: 600;
  }
  .gpu-pill.allowed.busy {
    background: rgba(250, 204, 21, 0.12);
    border-color: rgba(250, 204, 21, 0.55);
  }
  .gpu-pill.forbidden {
    opacity: 0.58;
    text-decoration: line-through;
  }
  .gpu-pill-sub { font-size: 10.5px; opacity: 0.85; font-weight: 400; }

  .var-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    margin-top: 4px;
  }
  .var-chip {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 11px;
    padding: 2px 7px;
    border-radius: 5px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--local-text);
    cursor: pointer;
    transition: all 0.14s;
  }
  .var-chip:hover {
    background: var(--accent-soft);
    border-color: var(--accent);
  }
  .quick-toggles-grid {
    display: flex;
    flex-wrap: wrap;
    gap: 10px 16px;
    margin-top: 8px;
  }
  .quick-toggles-grid .toggle-switch {
    font-size: 12px;
  }

  /* ── SSH Passwordless Mesh Matrix ── */
  .mesh-table-wrap {
    overflow: auto;
    border: 1px solid var(--border);
    border-radius: 12px;
    background: var(--surface-elevated);
    margin-top: 12px;
  }
  .mesh-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 12px;
  }
  .mesh-table th, .mesh-table td {
    border-bottom: 1px solid var(--border);
    border-right: 1px solid var(--border);
    padding: 9px 10px;
    text-align: center;
    white-space: nowrap;
  }
  .mesh-table th {
    background: var(--surface-muted);
    color: var(--text-strong);
    font-weight: 700;
    position: sticky;
    top: 0;
    z-index: 2;
  }
  .mesh-table td.mesh-row-head {
    text-align: left;
    font-weight: 600;
    color: var(--text-strong);
    background: var(--surface);
    position: sticky;
    left: 0;
    z-index: 1;
  }
  .mesh-pill {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 600;
    border: 1px solid transparent;
  }
  .mesh-pill.clickable { cursor: pointer; transition: transform 0.12s, filter 0.12s; }
  .mesh-pill.clickable:hover { transform: translateY(-1px); filter: brightness(1.1); }
  .mesh-pill.st-alias_ok { background: var(--success-bg); color: var(--success-text); border-color: rgba(74,222,128,0.3); }
  .mesh-pill.st-ip_ok { background: var(--local-bg); color: var(--local-text); border-color: rgba(96,165,250,0.4); }
  .mesh-pill.st-auth_needed { background: var(--warning-bg); color: var(--warning-text); border-color: rgba(250,204,21,0.4); }
  .mesh-pill.st-unreachable, .mesh-pill.st-source_offline { background: var(--error-bg); color: var(--error-text); border-color: rgba(248,113,113,0.3); opacity: 0.85; }

  /* ── Tab 3 & 4: Scrollable Settings Pages ── */
  .single-scroll-pane {
    flex: 1;
    overflow-y: auto;
    padding: 20px 28px;
  }
  .pane-inner { max-width: 820px; }

  .hidden-file-input { display: none; }

  /* ── Machine History Analysis Center Modal ── */
  .history-overlay {
    position: fixed;
    inset: 0;
    background: rgba(2, 6, 23, 0.76);
    backdrop-filter: blur(10px);
    z-index: 4000;
    display: none;
    align-items: center;
    justify-content: center;
    padding: 18px;
  }
  .history-overlay.open { display: flex; }
  .history-modal {
    width: min(1220px, 96vw);
    max-height: 92vh;
    display: flex;
    flex-direction: column;
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 18px;
    box-shadow: var(--shadow-popover);
    overflow: hidden;
  }
  .history-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    flex-wrap: wrap;
    padding: 15px 20px;
    border-bottom: 1px solid var(--border);
    background: var(--surface-elevated);
  }
  .history-head-left { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; min-width: 0; }
  .history-title { font-size: 17px; font-weight: 800; color: var(--text-strong); }
  .history-subtitle { color: var(--text-subtle); font-size: 12px; margin-top: 2px; }
  .history-host-Select {
    background: var(--surface-muted);
    color: var(--text-strong);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 13px;
    font-weight: 700;
    outline: none;
    cursor: pointer;
  }
  .history-head-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .history-controls { display: flex; gap: 5px; flex-wrap: wrap; align-items: center; }
  .history-range {
    border: 1px solid var(--border);
    background: var(--surface-muted);
    color: var(--text-muted);
    border-radius: 999px;
    padding: 5px 11px;
    cursor: pointer;
    font-size: 12px;
    font-weight: 600;
    transition: all 0.14s;
  }
  .history-range:hover { color: var(--text-strong); border-color: var(--border-hover); }
  .history-range.active {
    color: #fff;
    border-color: var(--accent);
    background: var(--accent);
  }
  .history-close {
    border: 1px solid var(--border);
    background: var(--surface-muted);
    color: var(--text-muted);
    border-radius: 10px;
    width: 32px;
    height: 30px;
    cursor: pointer;
    font-size: 18px;
    line-height: 1;
  }
  .history-close:hover { color: var(--text-strong); border-color: var(--border-hover); }
  .history-chart {
    flex: 1;
    overflow-y: auto;
    padding: 16px 20px 22px;
    display: flex;
    flex-direction: column;
    gap: 14px;
    position: relative;
  }
  .history-toolbar-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
  }
  .history-gpu-pills { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .history-gpu-pill {
    border: 1px solid var(--border);
    background: var(--surface-muted);
    color: var(--text-muted);
    border-radius: 8px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: all 0.12s;
  }
  .history-gpu-pill:hover { color: var(--text-strong); border-color: var(--border-hover); }
  .history-gpu-pill.active {
    background: var(--local-bg);
    color: var(--local-text);
    border-color: rgba(59, 130, 246, 0.55);
  }
  .history-kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 10px;
  }
  .history-kpi-card {
    background: var(--surface-elevated);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 10px 13px;
  }
  .history-kpi-label { font-size: 11px; color: var(--text-subtle); font-weight: 600; }
  .history-kpi-val { font-size: 17px; font-weight: 800; color: var(--text-strong); margin-top: 3px; }
  .history-kpi-sub { font-size: 11px; color: var(--text-muted); margin-top: 2px; }
  .history-inspector {
    position: sticky;
    top: -16px;
    z-index: 5;
    background: var(--surface-elevated);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 8px 13px;
    font-size: 12px;
    color: var(--text-muted);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    box-shadow: 0 4px 14px rgba(0,0,0,0.14);
  }
  .history-panels-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .history-panel-card {
    background: var(--surface-elevated);
    border: 1px solid var(--border);
    border-radius: 13px;
    padding: 11px 13px 10px;
    position: relative;
    display: flex;
    flex-direction: column;
  }
  .history-panel-card.span-full { grid-column: 1 / -1; }
  .history-panel-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 6px;
    flex-wrap: wrap;
  }
  .history-panel-title {
    font-size: 12.5px;
    font-weight: 700;
    color: var(--text-strong);
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .history-panel-unit { font-size: 11px; color: var(--text-subtle); font-weight: 500; }
  .history-panel-svg-wrap { position: relative; width: 100%; }
  .history-panel-svg-wrap svg { width: 100%; height: 185px; display: block; }
  .history-panel-card.compact-svg .history-panel-svg-wrap svg { height: 160px; }
  .history-hover { opacity: 0; pointer-events: none; transition: opacity 0.08s; }
  .history-tooltip {
    position: absolute;
    min-width: 180px;
    max-width: 320px;
    background: var(--surface);
    border: 1px solid var(--border-hover);
    color: var(--text);
    border-radius: 10px;
    padding: 8px 10px;
    font-size: 11.5px;
    box-shadow: var(--shadow-popover);
    pointer-events: none;
    display: none;
    z-index: 10;
  }
  .history-tooltip-title { color: var(--text-strong); font-weight: 800; margin-bottom: 5px; font-size: 11.5px; }
  .history-tooltip-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 2px; }
  .history-tooltip-label { display: inline-flex; align-items: center; gap: 5px; color: var(--text-muted); }
  .history-legend { display: flex; gap: 7px; flex-wrap: wrap; margin-top: 7px; font-size: 11.5px; }
  .history-legend-item {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 2px 7px;
    border-radius: 6px;
    background: var(--surface-muted);
    border: 1px solid transparent;
    color: var(--text-muted);
    cursor: pointer;
    user-select: none;
    transition: all 0.12s;
  }
  .history-legend-item:hover { border-color: var(--border-hover); color: var(--text-strong); }
  .history-legend-item.muted-series { opacity: 0.38; text-decoration: line-through; }
  .history-dot { width: 8px; height: 8px; border-radius: 999px; flex-shrink: 0; }
  .history-empty { color: var(--text-muted); padding: 54px 16px; text-align: center; font-size: 13px; }
  .history-section-card {
    background: var(--surface-elevated);
    border: 1px solid var(--border);
    border-radius: 13px;
    padding: 13px 15px;
  }
  .history-user-chips { display: flex; gap: 7px; flex-wrap: wrap; margin-top: 8px; }
  .history-user-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 600;
    background: var(--surface-muted);
    border: 1px solid var(--border);
    color: var(--text);
    cursor: pointer;
  }
  .history-user-chip:hover, .history-user-chip.active { border-color: var(--accent); color: var(--local-text); }
  .history-proc-table-wrap { max-height: 290px; overflow: auto; margin-top: 10px; border: 1px solid var(--border); border-radius: 10px; }
  .history-proc-table { width: 100%; border-collapse: collapse; font-size: 12px; }
  .history-proc-table th, .history-proc-table td {
    padding: 8px 10px;
    border-bottom: 1px solid var(--border);
    text-align: left;
    vertical-align: middle;
  }
  .history-proc-table th {
    background: var(--surface-muted);
    color: var(--text-subtle);
    font-weight: 700;
    font-size: 11px;
    position: sticky;
    top: 0;
    z-index: 1;
  }
  .history-cmd-cell {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 11.5px;
    color: var(--text);
    max-width: 480px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  @media (max-width: 960px) {
    .history-panels-grid { grid-template-columns: 1fr; }
  }

  @media (max-width: 980px) {
    body { padding: 14px; }
    .manager-body { flex-direction: column; }
    .manager-nav { width: 100%; flex-direction: row; overflow-x: auto; border-right: none; border-bottom: 1px solid var(--border); padding: 8px; }
    .nav-tab { white-space: nowrap; padding: 7px 11px; }
    .agent-split { grid-template-columns: 1fr; overflow-y: auto; }
    .agent-config-col { border-right: none; border-bottom: 1px solid var(--border); overflow: visible; }
    .servers-sidebar { width: 240px; }
    .zone-row { grid-template-columns: 1fr 1fr; }
  }
  @media (max-width: 680px) {
    .host-grid, body.compact .host-grid { grid-template-columns: 1fr; }
    .manager-pane.active { flex-direction: column; overflow-y: auto; }
    .servers-sidebar { width: 100%; max-height: 210px; border-right: none; border-bottom: 1px solid var(--border); }
    .form-grid, .form-grid-3 { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>

<div class="header">
  <h1>
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="30" height="30" style="vertical-align: middle;">
      <defs>
        <linearGradient id="logo-grad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#38bdf8"/>
          <stop offset="100%" stop-color="#a78bfa"/>
        </linearGradient>
      </defs>
      <rect x="4" y="4" width="56" height="56" rx="16" fill="url(#logo-grad)"/>
      <path d="M12 34 L22 34 L27 18 L33 46 L38 28 L43 34 L52 34" fill="none" stroke="white" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
    <span>gnvitop</span>
    <span class="header-host-sub">{{GNVITOP_HOST_INFO}}</span>
  </h1>
  <div class="header-right">
    <span class="status-text" id="update-time"></span>
    <div class="theme-toggle" data-tip="切换深色 / 浅色外观">
      <button onclick="setTheme('dark')" id="theme-dark">深色</button>
      <button onclick="setTheme('light')" id="theme-light">浅色</button>
    </div>
    <div class="mode-toggle">
      <button onclick="setMode('compact')" id="mode-compact" data-tip="紧凑视图">紧凑</button>
      <button onclick="setMode('normal')" id="mode-normal" data-tip="完整视图">展开</button>
    </div>
    <button class="btn-header btn-agent-studio" onclick="openManager('agent')" data-tip="按任务勾选可用机器与显卡，生成并导出给 Agent 的集群调度提示词">
      <span>&#129302; Agent 提示词</span>
    </button>
    <button class="btn-header btn-refresh" id="btn-refresh" onclick="refresh()">&#8635; 刷新</button>
    <button class="btn-header" id="settings-button" onclick="openManager('servers')" data-tip="打开管理中心：维护服务器、网段代理、Webhook/ntfy 通知与界面选项">
      <span>&#9881; 管理中心</span>
    </button>
  </div>
</div>

<div class="summary-bar" id="summary-bar"></div>

<div class="filter-bar" id="filter-bar">
  <div class="zone-pills" id="zone-filter-pills"></div>
  <div class="filter-right">
    <input class="search-input" id="host-search-input" placeholder="搜索主机 / IP / 网段 / 占用用户…" oninput="setHostSearch(this.value)">
    <button class="btn-tiny" onclick="collapseAllHosts(false)" data-tip="展开全部主机卡片">全展开</button>
    <button class="btn-tiny" onclick="collapseAllHosts(true)" data-tip="折叠全部主机卡片">全折叠</button>
  </div>
</div>

<div id="content">
  <div class="loading"><div class="spinner"></div><br>正在连接主机…</div>
</div>

<!-- ── Wide Management Center Modal ── -->
<div class="manager-overlay" id="manager-overlay" onmousedown="overlayMouseDown(event)" onclick="closeManagerOnBackdrop(event)">
  <div class="manager-modal" role="dialog" aria-modal="true" aria-labelledby="manager-title" onclick="event.stopPropagation()">
    <div class="manager-topbar">
      <div class="manager-brand">
        <div>
          <div class="manager-title" id="manager-title">集群管理与 Agent 工作台</div>
          <div class="manager-subtitle" id="manager-status-msg">管理远程服务器、网络借道关系、Agent 选卡提示词与 ntfy 推送通知</div>
        </div>
        <span class="dirty-badge" id="dirty-badge">有未保存的更改</span>
      </div>
      <div class="manager-top-actions">
        <button class="btn-secondary" id="btn-discard-changes" style="display:none" onclick="discardConfigChanges()">放弃修改</button>
        <button class="btn-primary" id="btn-save-all" onclick="saveAllConfigs()">&#128190; 保存全部设置</button>
        <button class="btn-secondary" onclick="closeManager()" aria-label="关闭">&times; 关闭</button>
      </div>
    </div>

    <div class="manager-body">
      <nav class="manager-nav">
        <button class="nav-tab active" data-tab="servers" onclick="switchManagerTab('servers')">&#128421; 服务器管理</button>
        <button class="nav-tab" data-tab="mesh" onclick="switchManagerTab('mesh')">&#128273; 免密互通</button>
        <button class="nav-tab" data-tab="agent" onclick="switchManagerTab('agent')">&#129302; Agent 提示词</button>
        <button class="nav-tab" data-tab="notify" onclick="switchManagerTab('notify')">&#128276; 通知 / ntfy</button>
        <button class="nav-tab" data-tab="general" onclick="switchManagerTab('general')">&#127912; 界面与备份</button>
      </nav>

      <!-- Tab 1: Servers Master-Detail -->
      <section class="manager-pane active" id="pane-servers">
        <div class="servers-sidebar">
          <div class="servers-sidebar-head">
            <div class="servers-sidebar-btns">
              <button class="btn-primary" style="flex:1;padding:6px 8px;font-size:12px" onclick="openQuickSshModal()" data-tip="粘贴 AutoDL / 云平台的一行 ssh 命令与密码，3 秒添加服务器">&#9889; 粘贴命令</button>
              <button class="btn-secondary" style="padding:6px 8px;font-size:12px" onclick="addServerConfig()">+ 手动</button>
              <button class="btn-secondary" style="padding:6px 8px;font-size:12px" onclick="importSshConfig(false)" data-tip="从 ~/.ssh/config 增量导入服务器">导入SSH</button>
            </div>
            <input class="f-input" id="srv-list-search" placeholder="筛选服务器名称 / IP / 网段…" oninput="renderServerSidebar()">
          </div>
          <div class="servers-list-scroll" id="srv-sidebar-list"></div>
        </div>
        <div class="servers-detail" id="srv-detail-pane"></div>
      </section>

      <!-- Tab 1.5: SSH Passwordless Mesh Matrix -->
      <section class="manager-pane" id="pane-mesh">
        <div class="single-scroll-pane">
          <div style="max-width:1020px" id="mesh-pane-content"></div>
        </div>
      </section>

      <!-- Tab 2: Agent Prompt Studio -->
      <section class="manager-pane" id="pane-agent">
        <div class="agent-layout">
          <div class="agent-preset-bar">
            <div class="preset-left">
              <span style="font-size:12.5px;font-weight:600;color:var(--text-muted)">当前任务方案：</span>
              <select class="f-select" style="width:200px" id="agent-preset-select" onchange="selectAgentPreset(this.value)"></select>
              <button class="btn-secondary" onclick="createAgentPreset()">+ 新建任务预设</button>
              <button class="btn-secondary" id="btn-rename-preset" onclick="renameAgentPreset()">重命名</button>
              <button class="btn-secondary btn-danger" id="btn-delete-preset" onclick="deleteAgentPreset()">删除预设</button>
            </div>
            <div class="preset-right">
              <button class="btn-secondary" onclick="pickOnlyIdleGpusAll()" data-tip="把所有已启用机器的可用卡快速设为当前物理空闲的 GPU">&#9889; 一键仅勾选当前空闲卡</button>
              <button class="btn-secondary" onclick="resetPresetAllGpus()" data-tip="恢复当前预设下所有机器为全部卡可用">全选所有卡</button>
            </div>
          </div>

          <div class="agent-split">
            <div class="agent-config-col" id="agent-config-col"></div>
            <div class="agent-preview-col">
              <div class="preview-head">
                <span style="font-size:12.5px;font-weight:700;color:var(--text-strong)">生成的提示词预览 (Markdown)</span>
                <div style="display:flex;gap:6px;flex-wrap:wrap">
                  <button class="btn-secondary" onclick="copyAgentPrompt()">&#128203; 复制提示词</button>
                  <button class="btn-secondary" onclick="downloadAgentPrompt()">&#11015; 下载 .md</button>
                  <button class="btn-primary" style="padding:6px 11px;font-size:12px" onclick="saveAndExportPromptNow()">&#128190; 保存并写入本地文件</button>
                </div>
              </div>
              <pre class="preview-code" id="agent-prompt-preview">正在生成提示词预览…</pre>
            </div>
          </div>
        </div>
      </section>

      <!-- Tab 3: Webhook / ntfy Notifications -->
      <section class="manager-pane" id="pane-notify">
        <div class="single-scroll-pane">
          <div class="pane-inner" id="notify-pane-content"></div>
        </div>
      </section>

      <!-- Tab 4: General & Config Backup -->
      <section class="manager-pane" id="pane-general">
        <div class="single-scroll-pane">
          <div class="pane-inner" id="general-pane-content"></div>
        </div>
      </section>
    </div>
  </div>
</div>

<input class="hidden-file-input" id="config-import-file" type="file" accept="application/json,.json" onchange="importConfigFile(this.files[0]); this.value='';">
<datalist id="zones-datalist"></datalist>

<!-- ── Machine History Analysis Center Modal ── -->
<div class="history-overlay" id="history-overlay" onmousedown="overlayMouseDown(event)" onclick="closeHistoryOnBackdrop(event)">
  <div class="history-modal" onclick="event.stopPropagation()">
    <div class="history-head">
      <div class="history-head-left">
        <button class="btn-tiny" onclick="stepHistoryHost(-1)" title="上一台主机">&#9664;</button>
        <div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <span class="history-title" id="history-title">历史监控中心</span>
            <select class="history-host-Select" id="history-host-select" onchange="if(this.value) openHistory(this.value)"></select>
          </div>
          <div class="history-subtitle" id="history-subtitle">采样数据保留 7 天。</div>
        </div>
        <button class="btn-tiny" onclick="stepHistoryHost(1)" title="下一台主机">&#9654;</button>
      </div>
      <div class="history-head-right">
        <div class="history-controls">
          <button class="history-range active" data-range="1h" onclick="setHistoryRange('1h')">1 小时</button>
          <button class="history-range" data-range="6h" onclick="setHistoryRange('6h')">6 小时</button>
          <button class="history-range" data-range="24h" onclick="setHistoryRange('24h')">24 小时</button>
          <button class="history-range" data-range="3d" onclick="setHistoryRange('3d')">3 天</button>
          <button class="history-range" data-range="7d" onclick="setHistoryRange('7d')">7 天</button>
          <button class="btn-tiny" onclick="if(historyHost) loadHistory(historyHost)" title="刷新历史数据">&#8635; 刷新</button>
        </div>
        <button class="history-close" onclick="closeHistory()" aria-label="关闭历史">&times;</button>
      </div>
    </div>
    <div class="history-chart" id="history-chart">
      <div class="history-empty">请选择一台主机查看历史。</div>
    </div>
  </div>
</div>

<!-- Quick Paste SSH Command Modal -->
<div class="ui-dialog-overlay" id="quick-ssh-overlay" onclick="if(event.target.id==='quick-ssh-overlay') closeQuickSshModal()">
  <div class="ui-dialog-box" style="width:min(540px, 95vw)" onclick="event.stopPropagation()">
    <div class="ui-dialog-title">&#9889; 粘贴 SSH 命令快速添加服务器</div>
    <div style="display:grid;gap:11px">
      <div class="field">
        <label>粘贴 SSH 登录指令（如 AutoDL / 矩池云 / 云主机连接命令）</label>
        <input class="f-input" id="qssh-cmd" placeholder="例如：ssh -p 42819 root@connect.westb.seetacloud.com" oninput="onQuickSshInput(this.value)">
        <span class="field-hint" id="qssh-parsed-hint">支持自动识别 -p 端口、user@host、-i 私钥路径与 -J 跳板机</span>
      </div>
      <div class="form-grid">
        <div class="field">
          <label>服务器别名 (Alias)</label>
          <input class="f-input" id="qssh-alias" placeholder="自动生成，可修改">
        </div>
        <div class="field">
          <label>所属网段 / 分组</label>
          <input class="f-input" list="zones-datalist" id="qssh-zone" value="临时租用" placeholder="临时租用 / 网段A">
        </div>
      </div>
      <div class="field">
        <label>SSH 登录密码（选填，免密机器留空）</label>
        <input class="f-input" type="password" id="qssh-password" placeholder="粘贴平台提供的登录密码">
      </div>
      <div class="field">
        <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px">
          <label class="toggle-switch">
            <input type="checkbox" id="qssh-ephemeral" checked>
            <span class="toggle-knob"></span>
            <span class="toggle-label">标记为临时租用机</span>
          </label>
          <div style="display:flex;gap:5px;flex-wrap:wrap">
            <button type="button" class="btn-tiny" onclick="setQuickSshDurationHours(12)">+12h</button>
            <button type="button" class="btn-tiny" onclick="setQuickSshDurationHours(24)">+24h</button>
            <button type="button" class="btn-tiny" onclick="setQuickSshDurationHours(72)">+3天</button>
            <button type="button" class="btn-tiny" onclick="setQuickSshDurationHours(168)">+7天</button>
            <button type="button" class="btn-tiny" onclick="document.getElementById('qssh-expires').value=''">不限</button>
          </div>
        </div>
        <input class="f-input" type="datetime-local" id="qssh-expires" style="margin-top:4px">
      </div>
    </div>
    <div class="ui-dialog-actions">
      <button type="button" class="btn-secondary" onclick="closeQuickSshModal()">取消</button>
      <button type="button" class="btn-primary" onclick="submitQuickSshAdd()">添加并立即连接</button>
    </div>
  </div>
</div>

<div class="ui-dialog-overlay" id="ui-dialog-overlay">
  <div class="ui-dialog-box" onclick="event.stopPropagation()">
    <div class="ui-dialog-title" id="ui-dialog-message"></div>
    <input class="f-input" id="ui-dialog-input" style="display:none;margin-top:4px" autocomplete="off">
    <div class="ui-dialog-actions">
      <button type="button" class="btn-secondary" id="ui-dialog-cancel">取消</button>
      <button type="button" class="btn-primary" id="ui-dialog-ok">确定</button>
    </div>
  </div>
</div>

<div id="ui-toast"></div>

<script>
// Universal tooltip for [data-tip] elements
(function() {
  const tip = document.createElement('div');
  tip.id = 'ui-tooltip';
  document.body.appendChild(tip);
  let hideTimer;
  document.addEventListener('mouseover', e => {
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

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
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
function overlayMouseDown(event) {
  _overlayMouseDown = event.target.id === 'manager-overlay' || event.target.id === 'history-overlay';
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
    if (document.getElementById('quick-ssh-overlay')?.classList.contains('open')) {
      closeQuickSshModal();
    } else if (document.getElementById('history-overlay').classList.contains('open')) {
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
        <button class="btn-secondary" onclick="refreshSingleHostNow('${escapeHtml(host.alias)}')" data-tip="立即单独探测并刷新该机器监控卡片">&#8635; 单机快刷</button>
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
            ${(!host.tailscale_ip && autoTsIp) ? `<button type="button" class="btn-secondary" onclick="updateSrv(${idx}, 'tailscale_ip', '${escapeHtml(autoTsIp)}'); renderServerDetail();">填入自动识别值 (${escapeHtml(autoTsIp)})</button>` : ''}
            ${(host.tailscale_ip || autoTsIp) ? `<button type="button" class="btn-secondary" onclick="copyAddressValue('${escapeHtml(host.tailscale_ip || autoTsIp)}', 'Tailscale 地址')">复制 TS 地址</button>` : ''}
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
          const srcJs = src.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
          const dstJs = dst.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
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
        return `<button type="button" class="${cls}" onclick="toggleSingleGpuForAgent('${escapeHtml(alias)}', ${g.index}, ${gpus.length})">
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
          <input class="f-input" style="max-width:220px;padding:4px 8px;font-size:12px" value="${escapeHtml(val)}" placeholder="留空表示全部允许，或如 0,2,3" onchange="parseManualGpuList('${escapeHtml(alias)}', this.value)">
          <span style="font-size:11px;color:var(--text-subtle)">${live ? (live.status === 'connecting' ? '正在连接…' : '当前离线，可手填卡号') : ''}</span>
        </div>
      `;
    }

    return `
      <div class="picker-host-card${enabled ? '' : ' host-off'}">
        <div class="picker-host-top">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <label class="toggle-switch">
              <input type="checkbox" ${enabled ? 'checked' : ''} onchange="setHostEnabledInActivePreset('${escapeHtml(alias)}', this.checked)">
              <span class="toggle-knob"></span>
              <span style="font-weight:700;color:var(--text-strong)">${escapeHtml(alias)}</span>
            </label>
            ${h.zone ? `<span class="meta-tag">${escapeHtml(h.zone)}</span>` : ''}
            ${h.is_ephemeral ? `<span class="meta-tag ephemeral-ok">临时租用</span>` : ''}
            <span style="font-size:11.5px;color:var(--text-subtle)">${gpus.length ? `${gpus.length}x ${escapeHtml(gpus[0].name)}` : ''}${escapeHtml(diskText)}</span>
          </div>
          <div style="display:flex;gap:6px">
            ${gpus.length ? `<button class="btn-tiny" onclick="pickOnlyIdleGpusForHost('${escapeHtml(alias)}')">仅勾空闲</button>` : ''}
            <button class="btn-tiny" onclick="setAllowedGpusInActivePreset('${escapeHtml(alias)}', null)">全选</button>
            ${!h.is_local ? `<button class="btn-tiny" onclick="openServerEditor('${escapeHtml(alias)}')">配置详情</button>` : ''}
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
    <button class="zone-pill${activeZoneFilter === p.key ? ' active' : ''}" onclick="setZoneFilter('${escapeHtml(p.key)}')">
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
        hostOrder = [...grid.querySelectorAll('.host-card')].map(c => c.dataset.alias);
        localStorage.setItem('gnvitop-order', JSON.stringify(hostOrder));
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

// ── History Chart Section (kept contiguous for test_history_dashboard.js) ──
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
    const a = Math.max(windowStart, Number(s.first_seen) || 0);
    const b = Math.min(windowEnd, Math.max(a, Number(s.last_seen) || a));
    if (b <= a) return;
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
    const cmdJs = cmd.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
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

function updateHistoryHover(event, panelId) {
  const st = _historyInteractiveState;
  if (!st || !st.points.length) return;
  const svg = document.getElementById(`history-svg-${panelId}`);
  if (!svg || !svg.getScreenCTM) return;
  const matrix = svg.getScreenCTM();
  if (!matrix) return;
  const pt = svg.createSVGPoint();
  pt.x = event.clientX;
  pt.y = event.clientY;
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
    let lx = event.clientX - rect.left + 14;
    let ty = event.clientY - rect.top + 10;
    if (lx + tw > rect.width - 6) lx = event.clientX - rect.left - tw - 14;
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
      const keyJs = def.key.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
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
      const uJs = uh.user.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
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
        <span>&#128269; 将鼠标移入下方任意图表，可跨面板同步对齐时间线并查看该时刻的占用人与程序</span>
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
    }
  });
}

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

function formatElapsedCompact(secs) {
  if (secs == null || isNaN(secs) || secs <= 0) return '';
  const s = Math.floor(secs);
  if (s >= 86400) return `${Math.floor(s / 86400)}d${Math.floor((s % 86400) / 3600)}h`;
  if (s >= 3600) return `${Math.floor(s / 3600)}h${Math.floor((s % 3600) / 60)}m`;
  if (s >= 60) return `${Math.floor(s / 60)}m`;
  return `${s}s`;
}

function renderProcessUsers(processes, hostUser) {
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
    const fullTip = `${user}（共 ${formatMB(info.mem)}）\n` + tipLines.join('\n──────────\n');
    return `<span class="${cls}" style="cursor:help" data-tip="${escapeHtml(fullTip)}">${escapeHtml(user)}<span class="user-mem">${formatMB(info.mem)}${dur ? ' · ' + dur : ''}</span></span>`;
  }).join('');
  return `<div class="gpu-users">${tags}</div>`;
}

function renderGPU(gpu, hostUser, isAllowedForAgent) {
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
        ${renderProcessUsers(gpu.processes, hostUser)}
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
      ${renderProcessUsers(gpu.processes, hostUser)}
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
        return renderGPU(g, host.user, isGpuAllowed);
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

    const aliasJs = host.alias.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
    const zoneTag = host.zone ? `<span class="meta-tag">${escapeHtml(host.zone)}</span>` : '';
    const ephTag = formatEphemeralTag(host);
    const showLanSub = host.lan_ip && host.lan_ip !== host.hostname;
    const showTsSub = host.tailscale_ip && (isLocal || host.tailscale_ip !== host.hostname);
    const tsJs = String(host.tailscale_ip || '').replace(/\\/g, '\\\\').replace(/'/g, "\\'");
    const lanJs = String(host.lan_ip || '').replace(/\\/g, '\\\\').replace(/'/g, "\\'");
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
    renderSummary(lastData.hosts);
    renderZoneFilterBar(lastData.hosts);
    renderHosts(lastData.hosts);
    updateTime(lastData.updated_at);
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
    lastData = data;
    renderSummary(data.hosts);
    renderZoneFilterBar(data.hosts);
    renderHosts(data.hosts);
    updateTime(data.updated_at);
    checkWatchedNotifications(data.hosts);
    scheduleConnectingHostsPoll();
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

  try {
    const cached = await fetchData(false);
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
</script>
</body>
</html>"""
