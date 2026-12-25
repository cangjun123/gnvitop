#!/usr/bin/env python3
"""GPU Monitor - Flask coordinator server wiring config, probes, SSH pool, history, and notifications."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import getpass
import gzip
import json
import os
import socket
import threading
import time
import warnings

from flask import Flask, Response, jsonify, request

warnings.filterwarnings("ignore", message=r".*has been moved to cryptography\.hazmat\.decrepit")
import paramiko

from . import __version__
from .config import (
    DEFAULT_DISK_PATH,
    DEFAULT_METRICS,
    DEFAULT_PROMPT_EXPORT_PATH,
    DEFAULT_TRANSFER_NOTE,
    DEFAULT_TUNNEL_PORT,
    PASSWORD_ENC_PREFIX,
    _VALID_EGRESS_MODES,
    _clamp_port,
    _dedupe_hosts,
    _host_endpoint_key,
    _normalize_agent_config,
    _normalize_allowed_gpus,
    _normalize_disk_path,
    _normalize_host_config,
    _normalize_local_agent,
    _normalize_metrics,
    _normalize_ui_prefs,
    _normalize_webhook_config,
    _normalize_zones,
    build_config_payload,
    decrypt_password,
    encrypt_password,
    load_secret_key,
    parse_ssh_config,
    public_host_config,
    public_webhook_config,
    read_config_payload,
    read_raw_config_file,
    update_ui_prefs,
    write_server_config,
)
from .dashboard import load_static_asset, render_index_html
from .history import HistoryStore
from .notifier import notification_monitor, send_notification, severity_for_event
from .probes import (
    COMBINED_CMD,
    CURRENT_USER,
    SYSTEM_CMD,
    SYSTEM_USERS,
    _GPU_QUERY,
    _MX_PROC_QUERY,
    _PROC_QUERY,
    _TPU_CHIP_QUERY,
    _TPU_PROC_QUERY,
    _UNIFIED_SPLIT,
    _WIN_NO_WINDOW,
    _as_float,
    _attach_mx_processes,
    _attach_processes,
    _attach_tpu_processes,
    _build_gpus,
    _build_mx_gpus,
    _build_tpu_gpus,
    _build_unified_probe_cmd,
    _filter_system_metrics,
    _is_tailscale_cgnat_ip,
    _nonneg_float,
    _parse_combined_output,
    _parse_elapsed_and_cmd,
    _parse_system_output,
    _read_local_tailscale_ip,
    _resolve_effective_tailscale_ip,
    _round_or_none,
    query_local_gpu,
    query_local_system,
)
from .prompt_builder import PROMPT_STYLE_PRESETS, build_agent_prompt, normalize_prompt_options, write_agent_prompt_file
from .ssh_mesh import probe_ssh_mesh, provision_ssh_trust
from .ssh_pool import (
    SSH_CONNECT_TIMEOUT,
    SSH_TIMEOUT,
    SshConnectionPool,
    TunnelManager,
    _NativeSshPipe,
    _close_ssh_pair,
    _is_ssh_pair_alive,
    _make_ssh_client,
    _open_host_ssh_session,
    _pool_conn_key,
    _resolve_jump_info,
    _win_ssh_exe,
)

app = Flask(__name__, static_folder=None)

SSH_CONFIG_PATH = os.path.expanduser("~/.ssh/config")
SERVER_CONFIG_PATH = os.path.expanduser("~/.gnvitop/servers.json")
SECRET_KEY_PATH = os.path.expanduser("~/.gnvitop/.secret")
RUNTIME_STATE_PATH = os.path.expanduser("~/.gnvitop/runtime.json")
HISTORY_PATH = os.path.expanduser("~/.gnvitop/history.jsonl")

HISTORY_RETENTION_SECONDS = 7 * 24 * 60 * 60
HISTORY_PRUNE_INTERVAL = 60 * 60
HISTORY_MAX_POINTS = 1200
HISTORY_RANGES = {
    "1h": 60 * 60,
    "6h": 6 * 60 * 60,
    "24h": 24 * 60 * 60,
    "3d": 3 * 24 * 60 * 60,
    "7d": HISTORY_RETENTION_SECONDS,
}

cache = {"data": [], "last_update": 0}
cache_lock = threading.Lock()
CACHE_TTL = 30
_config_version = 0
history_lock = threading.Lock()
_history_store = None

_ui_prefs_lock = threading.Lock()
_cached_ui_prefs = None
_cached_ui_prefs_path = None

_bg_refresh_running = False
_bg_refresh_lock = threading.Lock()
_on_refresh_callbacks = []

_gpu_stall_since = {}
_gpu_stall_lock = threading.Lock()


def _session_opener_proxy(host_info, hosts_by_alias=None):
    """Delegate through module-level _open_host_ssh_session so unittest patch.object works."""
    return _open_host_ssh_session(host_info, hosts_by_alias)


ssh_pool = SshConnectionPool(session_opener=_session_opener_proxy)
tunnel_manager = TunnelManager()


def register_refresh_callback(fn):
    """Register a callback(results, config_payload) invoked after full refresh passes."""
    if fn not in _on_refresh_callbacks:
        _on_refresh_callbacks.append(fn)


# ── Config Facades (forwarding dynamic module-level paths) ─────────────────────
def _load_secret_key():
    return load_secret_key(SECRET_KEY_PATH)


def _encrypt_password(plain):
    return encrypt_password(plain, SECRET_KEY_PATH, prefix=PASSWORD_ENC_PREFIX)


def _decrypt_password(token):
    return decrypt_password(token, SECRET_KEY_PATH, prefix=PASSWORD_ENC_PREFIX)


def _read_raw_config_file():
    return read_raw_config_file(SERVER_CONFIG_PATH)


def _set_cached_ui_prefs(prefs):
    global _cached_ui_prefs, _cached_ui_prefs_path
    if prefs is None:
        with _ui_prefs_lock:
            _cached_ui_prefs = None
            _cached_ui_prefs_path = None
        return _normalize_ui_prefs(None)
    norm = _normalize_ui_prefs(prefs)
    cur_path = os.fspath(SERVER_CONFIG_PATH)
    with _ui_prefs_lock:
        _cached_ui_prefs = norm
        _cached_ui_prefs_path = cur_path
    return norm


def _get_cached_ui_prefs():
    cur_path = os.fspath(SERVER_CONFIG_PATH)
    with _ui_prefs_lock:
        if _cached_ui_prefs is not None and _cached_ui_prefs_path == cur_path:
            return dict(_cached_ui_prefs)
    try:
        payload = load_config_payload()
        return _set_cached_ui_prefs(payload.get("ui_prefs"))
    except Exception:
        return _normalize_ui_prefs(None)


def save_server_config(
    hosts,
    monitor_local=True,
    metrics=None,
    local_disk_path=DEFAULT_DISK_PATH,
    zones=None,
    agent_config=None,
    webhook_config=None,
    open_browser=None,
    ui_prefs=None,
):
    saved = write_server_config(
        hosts,
        monitor_local=monitor_local,
        metrics=metrics,
        local_disk_path=local_disk_path,
        zones=zones,
        agent_config=agent_config,
        webhook_config=webhook_config,
        open_browser=open_browser,
        ui_prefs=ui_prefs,
        server_config_path=SERVER_CONFIG_PATH,
        secret_key_path=SECRET_KEY_PATH,
        ssh_config_path=SSH_CONFIG_PATH,
        prefix=PASSWORD_ENC_PREFIX,
    )
    _set_cached_ui_prefs(saved.get("ui_prefs"))
    return saved


def save_config_payload(payload):
    """Persist an imported config payload after normalization."""
    if not isinstance(payload, dict):
        raise ValueError("config payload must be an object")
    hosts = payload.get("hosts", [])
    if not isinstance(hosts, list):
        raise ValueError("hosts must be a list")
    monitor_local = bool(payload.get("monitor_local", True))
    metrics = _normalize_metrics(payload.get("metrics"))
    local_disk_path = _normalize_disk_path(
        payload.get("local_disk_path", payload.get("disk_path", DEFAULT_DISK_PATH))
    )
    wh = payload.get("webhook_config")
    if isinstance(wh, dict):
        wh = dict(wh)
        if wh.get("ntfy_password"):
            wh["ntfy_password"] = _decrypt_password(wh["ntfy_password"])
        if wh.get("ntfy_token"):
            wh["ntfy_token"] = _decrypt_password(wh["ntfy_token"])
    cleaned_hosts = []
    for h in hosts:
        if isinstance(h, dict):
            hc = dict(h)
            if hc.get("password"):
                hc["password"] = _decrypt_password(hc["password"])
            cleaned_hosts.append(hc)
    return save_server_config(
        cleaned_hosts,
        monitor_local,
        metrics,
        local_disk_path,
        zones=payload.get("zones", []),
        agent_config=payload.get("agent_config"),
        webhook_config=wh,
        open_browser=payload.get("open_browser", True),
        ui_prefs=payload.get("ui_prefs"),
    )


def load_config_payload():
    """Load full managed config payload, importing ~/.ssh/config on first run."""
    payload = read_config_payload(
        server_config_path=SERVER_CONFIG_PATH,
        secret_key_path=SECRET_KEY_PATH,
        ssh_config_path=SSH_CONFIG_PATH,
        prefix=PASSWORD_ENC_PREFIX,
    )
    _set_cached_ui_prefs(payload.get("ui_prefs"))
    return payload


def load_server_config():
    return load_config_payload()["hosts"]


def get_monitor_local():
    return load_config_payload()["monitor_local"]


def get_metric_config():
    return load_config_payload()["metrics"]


def get_local_disk_path_config():
    return load_config_payload()["local_disk_path"]


def import_ssh_hosts(replace=False):
    """Import hosts from SSH config into managed config."""
    payload = load_config_payload()
    monitor_local = payload["monitor_local"]
    metrics = payload["metrics"]
    local_disk_path = payload["local_disk_path"]
    imported = _dedupe_hosts(parse_ssh_config(SSH_CONFIG_PATH), default_metrics=metrics)
    if replace:
        save_server_config(imported, monitor_local, metrics, local_disk_path)
        return imported

    existing = payload["hosts"]
    endpoints = {_host_endpoint_key(h) for h in existing}
    merged = existing + [h for h in imported if _host_endpoint_key(h) not in endpoints]
    save_server_config(merged, monitor_local, metrics, local_disk_path)
    return merged


def _invalidate_cache():
    with cache_lock:
        cache["last_update"] = 0


# ── Remote Probe & Enrichment ─────────────────────────────────────────────────
def query_gpu(host_info, hosts_by_alias=None, metrics=None, use_pool=True):
    """SSH into a host and query system + GPU information in a single round trip."""
    alias = host_info["alias"]
    hostname = host_info["hostname"] or alias
    user = host_info["user"]
    port = host_info["port"]
    metrics = _normalize_metrics(host_info.get("metrics", metrics))
    disk_path = host_info.get("disk_path", DEFAULT_DISK_PATH)

    result = {
        "alias": alias,
        "hostname": hostname,
        "user": user or "unknown",
        "port": port,
        "status": "error",
        "error": None,
        "gpus": [],
        "system": {},
    }

    try:
        unified_cmd = _build_unified_probe_cmd(metrics, disk_path)
        _, raw_output, _ = ssh_pool.exec_command(
            host_info, unified_cmd, hosts_by_alias=hosts_by_alias, timeout=SSH_TIMEOUT, use_pool=use_pool
        )
        if _UNIFIED_SPLIT in raw_output:
            sys_out, gpu_raw = raw_output.split(_UNIFIED_SPLIT, 1)
        else:
            sys_out, gpu_raw = "", raw_output

        result["system"] = _filter_system_metrics(_parse_system_output(sys_out), metrics)
        if not metrics.get("gpu"):
            result["status"] = "ok"
            return result

        output = gpu_raw.strip()
        gpu_part, proc_part, vendor = _parse_combined_output(output)

        if not gpu_part:
            result["status"] = "no_gpu"
            result["error"] = "No supported GPU found (tried nvidia-smi, mx-smi, and TPU)"
        else:
            if vendor == "mx":
                gpus = _build_mx_gpus(gpu_part)
                if proc_part:
                    _attach_mx_processes(gpus, proc_part)
            elif vendor == "tpu":
                gpus = _build_tpu_gpus(gpu_part)
                if proc_part:
                    _attach_tpu_processes(gpus, proc_part)
                result["is_tpu"] = True
            else:
                gpus = _build_gpus(gpu_part)
                if proc_part:
                    _attach_processes(gpus, proc_part)
            result["gpus"] = gpus
            if gpus:
                result["status"] = "ok"
            else:
                result["status"] = "no_gpu"
                result["error"] = "No valid accelerator data returned"

    except paramiko.AuthenticationException:
        result["error"] = "Authentication failed"
    except paramiko.SSHException as e:
        result["error"] = f"SSH error: {e}"
    except TimeoutError:
        result["error"] = "Connection timed out"
    except OSError as e:
        result["error"] = f"Connection failed: {e}"
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"

    return result


def _sort_results(results):
    order = {"ok": 0, "connecting": 1, "no_gpu": 2, "error": 3}
    results.sort(key=lambda x: (
        0 if x.get("is_local") else 1,
        order.get(x["status"], 4),
        -len(x.get("gpus", [])),
        x["alias"],
    ))
    return results


def _annotate_gpu_hang_status(host_result, hang_minutes=20.0, now_ts=None):
    """Track continuous 0%-utilization duration for GPUs holding >= 1 GB process memory."""
    if not host_result or host_result.get("status") != "ok":
        return host_result
    alias = host_result.get("alias")
    if not alias:
        return host_result
    now = time.time() if now_ts is None else now_ts
    threshold_secs = max(60, int(float(hang_minutes or 20.0) * 60))
    with _gpu_stall_lock:
        for gpu in (host_result.get("gpus") or []):
            idx = gpu.get("index")
            if idx is None:
                continue
            procs = gpu.get("processes") or []
            used_mb = gpu.get("memory_used_mb") or 0
            util = gpu.get("gpu_utilization_pct")
            is_stalled_busy = bool(procs) and used_mb >= 1024 and (util is not None and 0 <= util <= 1)
            key = (alias, idx)
            if is_stalled_busy:
                started = _gpu_stall_since.setdefault(key, now)
                stalled_secs = max(0, int(now - started))
                gpu["stalled_seconds"] = stalled_secs
                gpu["suspected_hang"] = stalled_secs >= threshold_secs
            else:
                _gpu_stall_since.pop(key, None)
                gpu["stalled_seconds"] = 0
                gpu["suspected_hang"] = False
    return host_result


def _enrich_host_result(result, host_cfg=None, local_agent_cfg=None):
    """Attach non-secret topology & agent display metadata onto a host result."""
    enriched = dict(result)
    sys_ts = ((enriched.get("system") or {}).get("tailscale_ip") or enriched.get("auto_tailscale_ip") or "").strip()
    enriched["auto_tailscale_ip"] = sys_ts
    if enriched.get("is_local"):
        la = _normalize_local_agent(local_agent_cfg)
        enriched["zone"] = la["zone"]
        enriched["lan_ip"] = la["lan_ip"]
        enriched["tailscale_ip"] = _resolve_effective_tailscale_ip(la["tailscale_ip"], sys_ts)
        enriched["is_ephemeral"] = False
        enriched["expires_at"] = ""
        enriched["agent_enabled"] = la["agent_enabled"]
        enriched["allowed_gpus"] = la["allowed_gpus"]
        enriched["egress_mode"] = la["egress_mode"]
    elif host_cfg:
        enriched["zone"] = host_cfg.get("zone") or ""
        enriched["lan_ip"] = host_cfg.get("lan_ip") or ""
        enriched["tailscale_ip"] = _resolve_effective_tailscale_ip(
            host_cfg.get("tailscale_ip"), sys_ts, host_cfg.get("hostname") or enriched.get("hostname")
        )
        enriched["is_ephemeral"] = bool(host_cfg.get("is_ephemeral", False))
        enriched["expires_at"] = host_cfg.get("expires_at") or ""
        enriched["agent_enabled"] = bool(host_cfg.get("agent_enabled", True))
        enriched["allowed_gpus"] = host_cfg.get("allowed_gpus")
        enriched["egress_mode"] = host_cfg.get("egress_mode") or "direct"
    return enriched


# ── History, Sessions, Cluster Summary & Events ───────────────────────────────
def _short_proc_label(command):
    raw = str(command or "").strip()
    if not raw:
        return "proc"
    tokens = raw.split()
    exe = os.path.basename(tokens[0].replace("\\", "/"))
    if any(exe.startswith(p) for p in ("python", "torchrun", "bash", "sh", "accelerate", "deepspeed")):
        for idx, tok in enumerate(tokens[1:], start=1):
            if tok == "-m" and idx + 1 < len(tokens):
                return f"{exe} -m {tokens[idx + 1]}"[:36]
            if tok.startswith("-"):
                continue
            base = os.path.basename(tok.replace("\\", "/"))
            if base.endswith((".py", ".sh")) or "/" in tok:
                return base[:36]
    return exe[:36]


def _history_sample(host, timestamp):
    gpus = host.get("gpus") or []
    gpu_utils = []
    gpu_utils_by_idx = {}
    gpu_mem_used_by_idx = {}
    gpu_mem_total_by_idx = {}
    gpu_temperatures = {}
    gpu_power_by_idx = {}
    gpu_power_limit_by_idx = {}
    gpu_fan_by_idx = {}
    gpu_users_by_idx = {}

    for gpu in gpus:
        index = gpu.get("index")
        key = str(index) if index is not None else None
        util = _as_float(gpu.get("gpu_utilization_pct"))
        if util is not None and util >= 0:
            gpu_utils.append(util)
        temperature = _as_float(gpu.get("temperature_c"))
        mem_used = _as_float(gpu.get("memory_used_mb"))
        mem_total = _as_float(gpu.get("memory_total_mb"))
        p_draw = _nonneg_float(gpu.get("power_draw_w"), 1)
        p_limit = _nonneg_float(gpu.get("power_limit_w"), 1)
        fan = _nonneg_float(gpu.get("fan_speed_pct"), 1)

        if key is not None:
            gpu_temperatures[key] = (
                round(temperature, 1) if temperature is not None and temperature >= 0 else None
            )
            gpu_utils_by_idx[key] = round(util, 1) if util is not None and util >= 0 else None
            gpu_mem_used_by_idx[key] = round(mem_used, 1) if mem_used is not None and mem_used >= 0 else None
            if mem_total is not None and mem_total > 0:
                gpu_mem_total_by_idx[key] = round(mem_total, 1)
            if p_draw is not None:
                gpu_power_by_idx[key] = p_draw
            if p_limit is not None:
                gpu_power_limit_by_idx[key] = p_limit
            if fan is not None:
                gpu_fan_by_idx[key] = fan

            procs = gpu.get("processes") or []
            if procs:
                gpu_users_by_idx[key] = [
                    {
                        "u": str(p.get("user") or "unknown")[:24],
                        "m": round(float(p.get("gpu_memory_mb") or 0), 0),
                        "c": _short_proc_label(p.get("command")),
                    }
                    for p in procs[:6]
                ]

    mem_totals = [_as_float(g.get("memory_total_mb")) or 0 for g in gpus]
    mem_free = [_as_float(g.get("memory_free_mb")) for g in gpus]
    valid_mem_free = [v for v in mem_free if v is not None and v >= 0]
    gpu_memory_total = sum(v for v in mem_totals if v > 0)
    gpu_memory_free = sum(valid_mem_free)
    system = host.get("system") or {}
    cpu = system.get("cpu") or {}
    memory = system.get("memory") or {}
    disk = system.get("disk") or {}

    sample = {
        "timestamp": round(timestamp, 3),
        "alias": host.get("alias"),
        "hostname": host.get("hostname"),
        "status": host.get("status"),
        "is_local": bool(host.get("is_local")),
        "gpu_count": len(gpus),
        "gpu_util_avg": round(sum(gpu_utils) / len(gpu_utils), 1) if gpu_utils else None,
        "gpu_temperatures_c": gpu_temperatures,
        "gpu_utils_pct": gpu_utils_by_idx,
        "gpu_mem_used_mb": gpu_mem_used_by_idx,
        "gpu_memory_free_mb": round(gpu_memory_free, 1) if gpu_memory_total and valid_mem_free else None,
        "gpu_memory_free_pct": round(gpu_memory_free / gpu_memory_total * 100, 1) if gpu_memory_total and valid_mem_free else None,
        "cpu_pct": _round_or_none(cpu.get("usage_pct")),
        "memory_pct": _round_or_none(memory.get("usage_pct")),
        "disk_pct": _round_or_none(disk.get("usage_pct")),
    }
    if gpu_mem_total_by_idx:
        sample["gpu_mem_total_mb"] = gpu_mem_total_by_idx
    if gpu_power_by_idx:
        sample["gpu_power_w"] = gpu_power_by_idx
        sample["gpu_power_total_w"] = round(sum(gpu_power_by_idx.values()), 1)
    if gpu_power_limit_by_idx:
        sample["gpu_power_limit_w"] = gpu_power_limit_by_idx
    if gpu_fan_by_idx:
        sample["gpu_fan_pct"] = gpu_fan_by_idx
    if gpu_users_by_idx:
        sample["gpu_users"] = gpu_users_by_idx

    load1 = _round_or_none(cpu.get("load1"), 2)
    if load1 is not None:
        sample["cpu_load1"] = load1
    if memory.get("total_bytes"):
        sample["memory_used_gb"] = round((memory.get("used_bytes") or 0) / (1024 ** 3), 1)
        sample["memory_total_gb"] = round(memory["total_bytes"] / (1024 ** 3), 1)
    if disk.get("total_bytes"):
        sample["disk_free_gb"] = round((disk.get("free_bytes") or 0) / (1024 ** 3), 1)
        sample["disk_total_gb"] = round(disk["total_bytes"] / (1024 ** 3), 1)
    return sample


def _extract_sessions_batch(results, now):
    batch = []
    for host in results:
        alias = host.get("alias")
        if not alias or host.get("status") != "ok":
            continue
        for gpu in (host.get("gpus") or []):
            idx = gpu.get("index")
            if idx is None:
                continue
            for proc in (gpu.get("processes") or []):
                pid = proc.get("pid")
                if not pid:
                    continue
                batch.append({
                    "alias": alias,
                    "gpu_index": int(idx),
                    "pid": int(pid),
                    "user": proc.get("user") or "unknown",
                    "command": proc.get("command") or "",
                    "timestamp": now,
                    "mem_mb": float(proc.get("gpu_memory_mb") or 0.0),
                    "elapsed_seconds": proc.get("elapsed_seconds"),
                })
    return batch


def _get_history_store():
    global _history_store
    with history_lock:
        if _history_store is None or _history_store.legacy_path != os.fspath(HISTORY_PATH):
            _history_store = HistoryStore(HISTORY_PATH, HISTORY_RETENTION_SECONDS, HISTORY_PRUNE_INTERVAL)
        return _history_store


def record_history(results, timestamp=None):
    """Append compact host samples & process sessions to persistent history (7-day retention)."""
    if not results:
        return
    now = time.time() if timestamp is None else timestamp
    samples = [
        _history_sample(host, now)
        for host in results
        if host.get("alias")
    ]
    if not samples:
        return
    sessions_batch = _extract_sessions_batch(results, now)
    _get_history_store().record(samples, now, sessions_batch=sessions_batch)


def load_history(alias, range_key):
    seconds = HISTORY_RANGES.get(range_key, HISTORY_RANGES["1h"])
    cutoff = time.time() - seconds
    return _get_history_store().load(alias, cutoff, HISTORY_MAX_POINTS)


def load_history_sessions(alias, range_key):
    seconds = HISTORY_RANGES.get(range_key, HISTORY_RANGES["1h"])
    cutoff = time.time() - seconds
    return _get_history_store().load_sessions(alias, cutoff, max_sessions=400)


def record_event_log(events, now_ts=None):
    """Persist alert/status events into HistoryStore if supported."""
    if not events:
        return 0
    store = _get_history_store()
    rec_fn = getattr(store, "record_events", None)
    if callable(rec_fn):
        return rec_fn(events, now=now_ts)
    return 0


def _history_host_meta(alias):
    with cache_lock:
        live = next((h for h in cache["data"] if h.get("alias") == alias), None)
    if not live:
        return {}
    gpus_meta = {}
    for g in (live.get("gpus") or []):
        idx = g.get("index")
        if idx is not None:
            gpus_meta[str(idx)] = {
                "name": g.get("name") or "",
                "memory_total_mb": g.get("memory_total_mb"),
                "power_limit_w": g.get("power_limit_w"),
            }
    return {
        "hostname": live.get("hostname") or alias,
        "user": live.get("user") or "",
        "zone": live.get("zone") or "",
        "status": live.get("status") or "",
        "gpus": gpus_meta,
    }


# ── Host Discovery, Polling & Cache Reconciliation ────────────────────────────
def discover_gadi_nodes(hosts_by_alias):
    """SSH to each gadi-like login node and discover allocated GPU compute nodes via qstat."""
    discovered = []
    for alias, info in hosts_by_alias.items():
        hostname = info.get("hostname") or alias
        if not hostname.endswith(".nci.org.au") or info.get("proxy_jump"):
            continue
        try:
            client = _make_ssh_client(
                hostname, info.get("port", 22),
                info.get("user"), info.get("identity_file"),
                info.get("password"),
            )
            _, stdout, _ = client.exec_command(
                "qstat -u $(whoami) -n 2>/dev/null | grep -oE 'gadi-gpu-[a-z0-9-]+' | sort -u",
                timeout=SSH_TIMEOUT,
            )
            node_names = [n.strip() for n in stdout.read().decode().splitlines() if n.strip()]
            client.close()
        except Exception:
            continue

        for node in node_names:
            discovered.append({
                "alias": node,
                "hostname": f"{node}.gadi.nci.org.au",
                "user": info.get("user"),
                "port": 22,
                "identity_file": info.get("identity_file"),
                "password": info.get("password"),
                "proxy_jump": alias,
                "disk_path": info.get("disk_path", DEFAULT_DISK_PATH),
                "metrics": info.get("metrics", DEFAULT_METRICS),
            })
    return discovered


def _collect_query_hosts():
    payload = load_config_payload()
    hosts = [h for h in payload["hosts"] if h.get("enabled", True)]
    hosts_by_alias = {h["alias"]: h for h in hosts}
    for h in discover_gadi_nodes(hosts_by_alias):
        if h["alias"] not in hosts_by_alias:
            hosts.append(h)
            hosts_by_alias[h["alias"]] = h
    local_agent = (payload.get("agent_config") or {}).get("local_agent")
    hang_minutes = (((payload.get("webhook_config") or {}).get("events") or {}).get("gpu_hang_minutes")) or 20.0
    return (
        payload["monitor_local"],
        payload["metrics"],
        payload["local_disk_path"],
        hosts,
        hosts_by_alias,
        local_agent,
        hang_minutes,
    )


def iter_gpu_results():
    """Query all hosts concurrently, yielding each host result as it arrives."""
    monitor_local, metrics, local_disk_path, hosts, hosts_by_alias, local_agent, hang_minutes = _collect_query_hosts()
    results = []
    with ThreadPoolExecutor(max_workers=20) as executor:
        futures = {}
        if monitor_local:
            futures[executor.submit(query_local_gpu, metrics, local_disk_path)] = None
        for h in hosts:
            futures[executor.submit(query_gpu, h, hosts_by_alias, metrics)] = h
        for future in as_completed(futures):
            cfg_host = futures[future]
            raw_result = future.result()
            _annotate_gpu_hang_status(raw_result, hang_minutes=hang_minutes)
            host_result = _enrich_host_result(raw_result, cfg_host, local_agent)
            results.append(host_result)
            yield host_result
    record_history([r for r in results if r.get("status") != "connecting"])


def fetch_all_gpu_info():
    return _sort_results(list(iter_gpu_results()))


def _host_probe_signature(host):
    return (
        host.get("hostname") or host.get("alias"),
        host.get("port", 22),
        host.get("user"),
        host.get("identity_file"),
        host.get("password"),
        host.get("proxy_jump"),
        host.get("proxy_command"),
        host.get("disk_path", DEFAULT_DISK_PATH),
        tuple(sorted((host.get("metrics") or {}).items())),
    )


def _host_conn_signature(host):
    return (
        host.get("hostname") or host.get("alias"),
        host.get("port", 22),
        host.get("user"),
        host.get("identity_file"),
        host.get("password"),
        host.get("proxy_jump"),
        host.get("proxy_command"),
    )


def _connecting_placeholder(host, local_agent=None, is_local=False):
    if is_local:
        base = {
            "alias": "localhost",
            "hostname": socket.gethostname(),
            "user": CURRENT_USER,
            "port": 0,
            "status": "connecting",
            "error": "正在检测本机状态…",
            "gpus": [],
            "system": {},
            "is_local": True,
        }
        return _enrich_host_result(base, None, local_agent)
    base = {
        "alias": host["alias"],
        "hostname": host.get("hostname") or host["alias"],
        "user": host.get("user") or "unknown",
        "port": host.get("port", 22),
        "status": "connecting",
        "error": "正在连接并检测加速器…",
        "gpus": [],
        "system": {},
    }
    return _enrich_host_result(base, host, local_agent)


def _probe_selected_hosts_async(
    version, probe_local, dirty_hosts, hosts_by_alias, metrics, local_disk_path, local_agent, hang_minutes=20.0
):
    """Probe only newly added or modified hosts immediately and patch cache in-place."""
    if not probe_local and not dirty_hosts:
        return

    def _worker():
        probed_results = []
        with ThreadPoolExecutor(max_workers=min(10, (1 if probe_local else 0) + len(dirty_hosts))) as executor:
            futures = {}
            if probe_local:
                futures[executor.submit(query_local_gpu, metrics, local_disk_path)] = None
            for h in dirty_hosts:
                futures[executor.submit(query_gpu, h, hosts_by_alias, metrics)] = h
            for future in as_completed(futures):
                cfg_host = futures[future]
                try:
                    raw_res = future.result()
                except Exception as exc:
                    alias = "localhost" if cfg_host is None else cfg_host["alias"]
                    raw_res = {
                        "alias": alias,
                        "hostname": cfg_host.get("hostname") if cfg_host else socket.gethostname(),
                        "user": (cfg_host.get("user") if cfg_host else CURRENT_USER) or "unknown",
                        "port": cfg_host.get("port", 22) if cfg_host else 0,
                        "status": "error",
                        "error": str(exc),
                        "gpus": [],
                        "system": {},
                        "is_local": cfg_host is None,
                    }
                _annotate_gpu_hang_status(raw_res, hang_minutes=hang_minutes)
                enriched = _enrich_host_result(raw_res, cfg_host, local_agent)
                probed_results.append(enriched)
                with cache_lock:
                    if _config_version != version:
                        return
                    replaced = False
                    new_list = []
                    for item in cache["data"]:
                        if item.get("alias") == enriched["alias"]:
                            new_list.append(enriched)
                            replaced = True
                        else:
                            new_list.append(item)
                    if not replaced:
                        new_list.append(enriched)
                    cache["data"] = _sort_results(new_list)
                    cache["last_update"] = time.time()
        if probed_results:
            try:
                record_history(probed_results)
            except Exception:
                pass

    threading.Thread(target=_worker, daemon=True).start()


def _reconcile_cache_after_config_change(prev_payload, new_payload):
    """Synchronously align cache['data'] with saved config and immediately probe changed hosts."""
    global _config_version
    prev_hosts = {
        h["alias"]: h
        for h in (prev_payload.get("hosts") if isinstance(prev_payload, dict) else [])
        if h.get("enabled", True)
    }
    prev_local = bool(prev_payload.get("monitor_local", True)) if isinstance(prev_payload, dict) else True
    prev_local_disk = (prev_payload or {}).get("local_disk_path", DEFAULT_DISK_PATH)
    prev_metrics = (prev_payload or {}).get("metrics") or DEFAULT_METRICS

    enabled_hosts = [h for h in new_payload["hosts"] if h.get("enabled", True)]
    hosts_by_alias = {h["alias"]: h for h in enabled_hosts}
    local_agent = (new_payload.get("agent_config") or {}).get("local_agent")
    monitor_local = bool(new_payload.get("monitor_local", True))
    metrics = new_payload.get("metrics") or DEFAULT_METRICS
    local_disk_path = new_payload.get("local_disk_path", DEFAULT_DISK_PATH)

    dirty_hosts = []
    probe_local = False

    with cache_lock:
        _config_version += 1
        version = _config_version
        existing_by_alias = {item.get("alias"): item for item in cache["data"] if item.get("alias")}
        reconciled = []

        if monitor_local:
            local_prev = existing_by_alias.get("localhost")
            local_changed = (
                not prev_local
                or prev_local_disk != local_disk_path
                or tuple(sorted(prev_metrics.items())) != tuple(sorted(metrics.items()))
                or local_prev is None
            )
            if local_prev is None:
                reconciled.append(_connecting_placeholder(None, local_agent, is_local=True))
                probe_local = True
            else:
                reconciled.append(_enrich_host_result(local_prev, None, local_agent))
                if local_changed:
                    probe_local = True

        for h in enabled_hosts:
            alias = h["alias"]
            cached_item = existing_by_alias.get(alias)
            prev_h = prev_hosts.get(alias)
            if cached_item is None or prev_h is None or _host_conn_signature(prev_h) != _host_conn_signature(h):
                reconciled.append(_connecting_placeholder(h, local_agent, is_local=False))
                dirty_hosts.append(h)
            else:
                reconciled.append(_enrich_host_result(cached_item, h, local_agent))
                if _host_probe_signature(prev_h) != _host_probe_signature(h):
                    dirty_hosts.append(h)

        for alias, item in existing_by_alias.items():
            if alias == "localhost" or alias in hosts_by_alias:
                continue
            if str(item.get("hostname") or "").endswith(".gadi.nci.org.au"):
                reconciled.append(item)

        cache["data"] = _sort_results(reconciled)
        cache["last_update"] = time.time()

    hang_minutes = (((new_payload.get("webhook_config") or {}).get("events") or {}).get("gpu_hang_minutes")) or 20.0
    ssh_pool.prune(new_payload["hosts"])
    _probe_selected_hosts_async(
        version, probe_local, dirty_hosts, hosts_by_alias, metrics, local_disk_path, local_agent,
        hang_minutes=hang_minutes,
    )


def _run_refresh_callbacks(data):
    if not _on_refresh_callbacks:
        return
    try:
        cfg_payload = load_config_payload()
    except Exception:
        return
    for fn in list(_on_refresh_callbacks):
        try:
            fn(data, cfg_payload)
        except Exception:
            app.logger.exception("Refresh callback failed")


def _do_background_refresh():
    global _bg_refresh_running
    try:
        with cache_lock:
            start_version = _config_version
        data = fetch_all_gpu_info()
        applied = False
        with cache_lock:
            if _config_version == start_version:
                cache["data"] = data
                cache["last_update"] = time.time()
                applied = True
        if applied:
            _run_refresh_callbacks(data)
    finally:
        with _bg_refresh_lock:
            _bg_refresh_running = False


def _trigger_background_refresh():
    global _bg_refresh_running
    with _bg_refresh_lock:
        if _bg_refresh_running:
            return
        _bg_refresh_running = True
    threading.Thread(target=_do_background_refresh, daemon=True).start()


def _start_background_warmer():
    def _prepare_history():
        try:
            _get_history_store().prepare()
        except Exception:
            app.logger.exception("Could not prepare history storage")

    threading.Thread(target=_prepare_history, daemon=True).start()

    def _warmer():
        _do_background_refresh()
        while True:
            time.sleep(CACHE_TTL)
            _do_background_refresh()

    threading.Thread(target=_warmer, daemon=True).start()


# Wire 24/7 SQLite event recording + configured webhook pushes
if hasattr(notification_monitor, "set_event_recorder"):
    notification_monitor.set_event_recorder(record_event_log)
register_refresh_callback(notification_monitor.evaluate)


# ── HTTP Compression & Static Asset Delivery ──────────────────────────────────
_COMPRESSIBLE_PREFIXES = (
    "text/html",
    "text/css",
    "text/markdown",
    "application/javascript",
    "application/json",
    "image/svg+xml",
)


def _compress_after_request(response):
    """Gzip static & JSON responses >= 1 KB for fast remote Tailscale loading."""
    try:
        if (
            response.direct_passthrough
            or getattr(response, "is_streamed", False)
            or response.status_code < 200
            or response.status_code >= 300
        ):
            return response
        ctype = (response.mimetype or response.headers.get("Content-Type") or "").lower()
        if not ctype.startswith(_COMPRESSIBLE_PREFIXES):
            return response
        if "Content-Encoding" in response.headers:
            return response
        accept_enc = (getattr(request, "headers", None) or {}).get("Accept-Encoding", "")
        if "gzip" not in accept_enc.lower():
            return response
        raw = response.get_data()
        if len(raw) < 1024:
            return response
        compressed = gzip.compress(raw, compresslevel=5)
        if len(compressed) >= len(raw):
            return response
        response.set_data(compressed)
        response.headers["Content-Encoding"] = "gzip"
        response.headers["Content-Length"] = str(len(compressed))
        vary = response.headers.get("Vary", "")
        if "accept-encoding" not in vary.lower():
            response.headers["Vary"] = f"{vary}, Accept-Encoding".lstrip(", ")
    except Exception:
        pass
    return response


if hasattr(app, "after_request"):
    app.after_request(_compress_after_request)


@app.route("/")
def index():
    host_info = f"{getpass.getuser()}@{socket.gethostname()}"
    html = render_index_html(host_info=host_info, version=__version__)
    return Response(html, mimetype="text/html", headers={"Cache-Control": "no-cache"})


@app.route("/static/<path:filename>")
def serve_static(filename):
    loaded = load_static_asset(filename)
    if loaded is None:
        return Response("Not found", status=404, mimetype="text/plain")
    raw, mime, etag = loaded
    if_none_match = (getattr(request, "headers", None) or {}).get("If-None-Match", "")
    if if_none_match and etag in if_none_match:
        return Response(
            b"",
            status=304,
            headers={"ETag": etag, "Cache-Control": "public, max-age=3600", "Vary": "Accept-Encoding"},
        )
    return Response(
        raw,
        mimetype=mime,
        headers={
            "ETag": etag,
            "Cache-Control": "public, max-age=3600",
            "Vary": "Accept-Encoding",
        },
    )


@app.route("/api/gpus")
def api_gpus():
    """Return cached data immediately (+ cross-device ui_prefs); trigger background refresh if stale."""
    now = time.time()
    with cache_lock:
        data = cache["data"]
        last_update = cache["last_update"]

    if now - last_update > CACHE_TTL:
        _trigger_background_refresh()

    return jsonify({
        "hosts": data,
        "updated_at": last_update,
        "ui_prefs": _get_cached_ui_prefs(),
    })


@app.route("/healthz")
def healthz():
    return jsonify({"ok": True, "version": __version__})


# ── Configuration & Cross-Device UI Preferences Endpoints ─────────────────────
def _public_config_response(saved):
    with cache_lock:
        cached_hosts = list(cache["data"])
        updated_at = cache["last_update"]
    return {
        "hosts": [public_host_config(h) for h in saved["hosts"]],
        "monitor_local": saved["monitor_local"],
        "open_browser": bool(saved.get("open_browser", True)),
        "metrics": saved["metrics"],
        "local_disk_path": saved["local_disk_path"],
        "zones": saved.get("zones", []),
        "agent_config": saved.get("agent_config", _normalize_agent_config(None)),
        "prompt_style_presets": PROMPT_STYLE_PRESETS,
        "webhook_config": public_webhook_config(saved.get("webhook_config")),
        "ui_prefs": _normalize_ui_prefs(saved.get("ui_prefs")),
        "config_path": SERVER_CONFIG_PATH,
        "ssh_config_path": SSH_CONFIG_PATH,
        "cached_hosts": cached_hosts,
        "updated_at": updated_at,
    }


def _maybe_auto_export_prompt(saved_payload):
    agent_cfg = (saved_payload or {}).get("agent_config") or {}
    if not agent_cfg.get("auto_export_enabled", True):
        return None
    export_path = agent_cfg.get("auto_export_path")
    if not export_path:
        return None
    try:
        with cache_lock:
            live_hosts = list(cache["data"])
        return write_agent_prompt_file(saved_payload, live_hosts=live_hosts)
    except Exception:
        app.logger.exception("Failed to auto-export agent prompt")
        return None


@app.route("/api/config/hosts", methods=["GET"])
def api_config_hosts():
    payload = load_config_payload()
    return jsonify(_public_config_response(payload))


@app.route("/api/config/hosts", methods=["POST"])
def api_save_config_hosts():
    payload = request.get_json(silent=True) or {}
    prev_payload = load_config_payload()

    hosts = payload.get("hosts", prev_payload["hosts"])
    if not isinstance(hosts, list):
        return jsonify({"error": "hosts must be a list"}), 400

    monitor_local = bool(payload.get("monitor_local", prev_payload["monitor_local"]))
    open_browser = bool(payload.get("open_browser", prev_payload.get("open_browser", True)))
    metrics = _normalize_metrics(payload.get("metrics", prev_payload["metrics"]))
    local_disk_path = _normalize_disk_path(
        payload.get("local_disk_path", payload.get("disk_path", prev_payload["local_disk_path"]))
    )
    existing_passwords = {
        h["alias"]: h.get("password")
        for h in prev_payload["hosts"]
        if h.get("password")
    }
    normalized = []
    for host in hosts:
        if not isinstance(host, dict):
            continue
        merged = dict(host)
        if merged.get("password") == "__KEEP__":
            merged["password"] = existing_passwords.get(str(merged.get("alias") or "").strip())
        normalized.append(_normalize_host_config(merged, default_metrics=metrics))

    zones = payload.get("zones") if "zones" in payload else prev_payload.get("zones", [])
    agent_config = payload.get("agent_config") if "agent_config" in payload else prev_payload.get("agent_config")

    prev_wh = prev_payload.get("webhook_config") or {}
    if "webhook_config" in payload and isinstance(payload.get("webhook_config"), dict):
        merged_wh = dict(payload["webhook_config"])
        if merged_wh.get("ntfy_password") == "__KEEP__":
            merged_wh["ntfy_password"] = prev_wh.get("ntfy_password")
        if merged_wh.get("ntfy_token") == "__KEEP__":
            merged_wh["ntfy_token"] = prev_wh.get("ntfy_token")
        webhook_config = _normalize_webhook_config(merged_wh)
    else:
        webhook_config = prev_wh

    ui_prefs = prev_payload.get("ui_prefs")
    if isinstance(payload.get("ui_prefs"), dict):
        merged_ui = dict(ui_prefs or {})
        merged_ui.update(payload["ui_prefs"])
        if not merged_ui.get("updated_at"):
            merged_ui["updated_at"] = round(time.time(), 3)
        ui_prefs = _normalize_ui_prefs(merged_ui)

    saved = save_server_config(
        normalized,
        monitor_local,
        metrics,
        local_disk_path,
        zones=zones,
        agent_config=agent_config,
        webhook_config=webhook_config,
        open_browser=open_browser,
        ui_prefs=ui_prefs,
    )
    _reconcile_cache_after_config_change(prev_payload, saved)
    tunnel_manager.sync(saved["hosts"])
    exported_path = _maybe_auto_export_prompt(saved)
    resp = _public_config_response(saved)
    if exported_path:
        resp["exported_prompt_path"] = exported_path
    return jsonify(resp)


@app.route("/api/config/ui-prefs", methods=["GET"])
def api_get_ui_prefs():
    return jsonify({"ui_prefs": _get_cached_ui_prefs()})


@app.route("/api/config/ui-prefs", methods=["POST"])
def api_save_ui_prefs():
    body = request.get_json(silent=True) or {}
    if body.get("if_uninitialized"):
        cur = _get_cached_ui_prefs()
        if (cur.get("updated_at") or 0) > 0:
            return jsonify({"ok": True, "skipped": True, "ui_prefs": cur})
    updated = update_ui_prefs(
        body,
        server_config_path=SERVER_CONFIG_PATH,
        secret_key_path=SECRET_KEY_PATH,
        ssh_config_path=SSH_CONFIG_PATH,
        prefix=PASSWORD_ENC_PREFIX,
    )
    _set_cached_ui_prefs(updated)
    return jsonify({"ok": True, "ui_prefs": updated})


@app.route("/api/tunnels")
def api_tunnels():
    return jsonify({"tunnels": tunnel_manager.statuses()})


@app.route("/api/config/export", methods=["GET"])
def api_export_config():
    payload = load_config_payload()
    body = json.dumps(payload, indent=2, ensure_ascii=False)
    return Response(
        body,
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=gnvitop-config.json"},
    )


@app.route("/api/config/import", methods=["POST"])
def api_import_config():
    payload = request.get_json(silent=True)
    prev_payload = load_config_payload()
    try:
        saved = save_config_payload(payload)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    _reconcile_cache_after_config_change(prev_payload, saved)
    tunnel_manager.sync(saved["hosts"])
    _maybe_auto_export_prompt(saved)
    return jsonify(_public_config_response(saved))


@app.route("/api/config/import-ssh", methods=["POST"])
def api_import_ssh_config():
    payload = request.get_json(silent=True) or {}
    prev_payload = load_config_payload()
    import_ssh_hosts(replace=bool(payload.get("replace")))
    saved = load_config_payload()
    _reconcile_cache_after_config_change(prev_payload, saved)
    tunnel_manager.sync(saved["hosts"])
    _maybe_auto_export_prompt(saved)
    return jsonify(_public_config_response(saved))


@app.route("/api/config/test", methods=["POST"])
def api_test_host():
    payload = request.get_json(silent=True) or {}
    host = payload.get("host")
    if not isinstance(host, dict):
        return jsonify({"error": "host is required"}), 400

    merged = dict(host)
    if merged.get("password") == "__KEEP__":
        saved = load_server_config()
        by_endpoint = {_host_endpoint_key(h): h for h in saved}
        by_alias = {h["alias"]: h for h in saved}
        saved_host = by_endpoint.get(_host_endpoint_key(merged)) or by_alias.get(
            str(merged.get("alias") or "").strip()
        )
        merged["password"] = (saved_host or {}).get("password")

    normalized = _normalize_host_config(merged)
    normalized["metrics"] = {**_normalize_metrics(normalized.get("metrics")), "gpu": True}
    hosts_by_alias = {h["alias"]: h for h in load_server_config()}
    return jsonify(query_gpu(normalized, hosts_by_alias, use_pool=False))


# ── Single-Host History, Cluster Analytics & Event Timeline Endpoints ─────────
@app.route("/api/history")
def api_history():
    alias = str(request.args.get("host") or "").strip()
    range_key = str(request.args.get("range") or "1h").strip()
    if not alias:
        return jsonify({"error": "host is required"}), 400
    if range_key not in HISTORY_RANGES:
        range_key = "1h"
    return jsonify({
        "host": alias,
        "range": range_key,
        "retention_seconds": HISTORY_RETENTION_SECONDS,
        "points": load_history(alias, range_key),
        "sessions": load_history_sessions(alias, range_key),
        "host_meta": _history_host_meta(alias),
    })


@app.route("/api/history/cluster")
def api_cluster_history():
    range_key = str(request.args.get("range") or "24h").strip()
    if range_key not in HISTORY_RANGES:
        range_key = "24h"
    now = time.time()
    cutoff = now - HISTORY_RANGES[range_key]
    store = _get_history_store()
    summary = store.load_cluster_summary(cutoff, now=now)

    # Enrich per-host entries with live/configured zone & GPU model name
    cfg = load_config_payload()
    cfg_by_alias = {h["alias"]: h for h in cfg.get("hosts", []) if h.get("alias")}
    la = ((cfg.get("agent_config") or {}).get("local_agent") or {})
    with cache_lock:
        live_by_alias = {h.get("alias"): h for h in cache["data"] if h.get("alias")}

    for h_entry in summary.get("hosts", []):
        alias = h_entry.get("alias")
        live = live_by_alias.get(alias) or {}
        ch = la if alias == "localhost" else (cfg_by_alias.get(alias) or {})
        h_entry["zone"] = live.get("zone") or ch.get("zone") or ""
        h_entry["is_ephemeral"] = bool(live.get("is_ephemeral") or ch.get("is_ephemeral"))
        gpus = live.get("gpus") or []
        h_entry["gpu_model"] = gpus[0].get("name") if gpus else ""
        h_entry["live_status"] = live.get("status") or ""

    summary["range"] = range_key
    summary["retention_seconds"] = HISTORY_RETENTION_SECONDS
    return jsonify(summary)


@app.route("/api/events", methods=["GET"])
def api_get_events():
    range_key = str(request.args.get("range") or "7d").strip()
    alias = str(request.args.get("host") or "").strip() or None
    event_type = str(request.args.get("type") or "").strip() or None
    try:
        limit = min(max(int(request.args.get("limit") or 200), 1), 1000)
    except (TypeError, ValueError):
        limit = 200
    if range_key == "all":
        cutoff = 0.0
    else:
        seconds = HISTORY_RANGES.get(range_key, HISTORY_RETENTION_SECONDS)
        cutoff = time.time() - seconds
    store = _get_history_store()
    events = store.load_events(cutoff=cutoff, alias=alias, event_type=event_type, limit=limit)
    latest_ts = events[0]["timestamp"] if events else 0.0
    return jsonify({
        "range": range_key,
        "events": events,
        "latest_ts": latest_ts,
        "count": len(events),
    })


@app.route("/api/events/clear", methods=["POST"])
def api_clear_events():
    body = request.get_json(silent=True) or {}
    alias = str(body.get("host") or "").strip() or None
    deleted = _get_history_store().clear_events(alias=alias)
    return jsonify({"ok": True, "deleted": deleted})


# ── Live Refresh & SSE Streaming ──────────────────────────────────────────────
@app.route("/api/refresh")
def api_refresh():
    with cache_lock:
        start_version = _config_version
    fresh = fetch_all_gpu_info()
    applied = False
    with cache_lock:
        if _config_version == start_version:
            cache["data"] = fresh
            cache["last_update"] = time.time()
            applied = True
        snapshot = list(cache["data"])
        updated_at = cache["last_update"]
    if applied:
        _run_refresh_callbacks(fresh)
    return jsonify({
        "hosts": snapshot,
        "updated_at": updated_at,
        "ui_prefs": _get_cached_ui_prefs(),
    })


@app.route("/api/refresh/<path:alias>", methods=["POST"])
def api_refresh_single_host(alias):
    alias = alias.strip()
    cfg = load_config_payload()
    local_agent = (cfg.get("agent_config") or {}).get("local_agent")
    metrics = cfg.get("metrics") or DEFAULT_METRICS
    hang_minutes = (((cfg.get("webhook_config") or {}).get("events") or {}).get("gpu_hang_minutes")) or 20.0
    with cache_lock:
        start_version = _config_version

    if alias == "localhost" and cfg.get("monitor_local", True):
        raw = query_local_gpu(metrics, cfg.get("local_disk_path", DEFAULT_DISK_PATH))
        _annotate_gpu_hang_status(raw, hang_minutes=hang_minutes)
        enriched = _enrich_host_result(raw, None, local_agent)
    else:
        enabled_hosts = [h for h in cfg["hosts"] if h.get("enabled", True)]
        hosts_by_alias = {h["alias"]: h for h in enabled_hosts}
        target = hosts_by_alias.get(alias)
        if not target:
            return jsonify({"error": f"host '{alias}' not found or disabled"}), 404
        raw = query_gpu(target, hosts_by_alias, metrics)
        _annotate_gpu_hang_status(raw, hang_minutes=hang_minutes)
        enriched = _enrich_host_result(raw, target, local_agent)

    with cache_lock:
        if _config_version == start_version:
            replaced = False
            updated = []
            for item in cache["data"]:
                if item.get("alias") == alias:
                    updated.append(enriched)
                    replaced = True
                else:
                    updated.append(item)
            if not replaced:
                updated.append(enriched)
            cache["data"] = _sort_results(updated)
            cache["last_update"] = time.time()
        current_hosts = list(cache["data"])
        updated_at = cache["last_update"]

    try:
        record_history([enriched])
    except Exception:
        pass
    return jsonify({"host": enriched, "hosts": current_hosts, "updated_at": updated_at})


@app.route("/api/stream")
def api_stream():
    def generate():
        with cache_lock:
            start_version = _config_version
        results = []
        for host_result in iter_gpu_results():
            results.append(host_result)
            yield f"data: {json.dumps({'host': host_result})}\n\n"

        sorted_results = _sort_results(results)
        updated_at = time.time()
        applied = False
        with cache_lock:
            if _config_version == start_version:
                cache["data"] = sorted_results
                cache["last_update"] = updated_at
                applied = True
            else:
                updated_at = cache["last_update"]
        if applied:
            _run_refresh_callbacks(sorted_results)

        yield f"data: {json.dumps({'done': True, 'updated_at': updated_at})}\n\n"

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── Agent Prompt, Webhook Notification & SSH Mesh Endpoints ───────────────────
@app.route("/api/agent/prompt", methods=["GET"])
def api_get_agent_prompt():
    cfg = load_config_payload()
    preset_id = request.args.get("preset") or None
    sync = str(request.args.get("sync") or "").strip() in ("1", "true", "yes")
    download = str(request.args.get("download") or "").strip() in ("1", "true", "yes")
    with cache_lock:
        live_hosts = list(cache["data"])
    md = build_agent_prompt(cfg, live_hosts=live_hosts, preset_id=preset_id)
    synced_path = None
    if sync:
        synced_path = write_agent_prompt_file(cfg, live_hosts=live_hosts, preset_id=preset_id)
    if download:
        return Response(
            md,
            mimetype="text/markdown; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=CLUSTER_PROMPT.md"},
        )
    return jsonify({
        "markdown": md,
        "preset": preset_id or (cfg.get("agent_config") or {}).get("active_preset") or "default",
        "auto_export_path": (cfg.get("agent_config") or {}).get("auto_export_path") or DEFAULT_PROMPT_EXPORT_PATH,
        "synced_path": synced_path,
    })


@app.route("/api/agent/prompt/preview", methods=["POST"])
def api_preview_agent_prompt():
    body = request.get_json(silent=True) or {}
    saved = load_config_payload()
    metrics = _normalize_metrics(body.get("metrics", saved["metrics"]))
    raw_hosts = body.get("hosts", saved["hosts"])
    hosts = _dedupe_hosts(raw_hosts if isinstance(raw_hosts, list) else saved["hosts"], default_metrics=metrics)
    draft_payload = {
        "monitor_local": bool(body.get("monitor_local", saved["monitor_local"])),
        "local_disk_path": _normalize_disk_path(body.get("local_disk_path", saved["local_disk_path"])),
        "metrics": metrics,
        "hosts": hosts,
        "zones": _normalize_zones(body.get("zones", saved.get("zones", []))),
        "agent_config": _normalize_agent_config(body.get("agent_config", saved.get("agent_config"))),
        "webhook_config": _normalize_webhook_config(body.get("webhook_config", saved.get("webhook_config"))),
    }
    preset_id = body.get("preset") or None
    with cache_lock:
        live_hosts = list(cache["data"])
    md = build_agent_prompt(draft_payload, live_hosts=live_hosts, preset_id=preset_id)
    return jsonify({
        "markdown": md,
        "auto_export_path": draft_payload["agent_config"]["auto_export_path"],
    })


@app.route("/api/agent/prompt/export", methods=["POST"])
def api_export_agent_prompt_file():
    body = request.get_json(silent=True) or {}
    cfg = load_config_payload()
    preset_id = body.get("preset") or None
    target_path = body.get("path") or None
    with cache_lock:
        live_hosts = list(cache["data"])
    try:
        written = write_agent_prompt_file(
            cfg, live_hosts=live_hosts, preset_id=preset_id, target_path=target_path
        )
    except OSError as e:
        return jsonify({"error": f"写入提示词文件失败: {e}"}), 500
    md = build_agent_prompt(cfg, live_hosts=live_hosts, preset_id=preset_id)
    return jsonify({"ok": True, "path": written, "markdown": md})


@app.route("/api/notify/test", methods=["POST"])
def api_notify_test():
    body = request.get_json(silent=True) or {}
    saved = load_config_payload()
    saved_wh = saved.get("webhook_config") or {}
    draft_wh = body.get("webhook_config")
    if isinstance(draft_wh, dict):
        merged = dict(draft_wh)
        if merged.get("ntfy_password") == "__KEEP__":
            merged["ntfy_password"] = saved_wh.get("ntfy_password")
        if merged.get("ntfy_token") == "__KEEP__":
            merged["ntfy_token"] = saved_wh.get("ntfy_token")
        wh = _normalize_webhook_config(merged)
    else:
        wh = saved_wh

    title = body.get("title") or "gnvitop 通知测试"
    message = body.get("message") or f"来自 gnvitop ({socket.gethostname()}) 的测试消息：Webhook / ntfy 连通正常！"
    ok, detail = send_notification(wh, title=title, message=message, event_type="test", host=socket.gethostname())
    return jsonify({"ok": ok, "detail": detail}), (200 if ok else 400)


@app.route("/api/notify/send", methods=["POST"])
def api_notify_send():
    body = request.get_json(silent=True) or {}
    cfg = load_config_payload()
    wh = cfg.get("webhook_config") or {}
    title = str(body.get("title") or "gnvitop Agent 通知").strip()
    message = str(body.get("message") or "").strip()
    if not message:
        return jsonify({"ok": False, "error": "message is required"}), 400
    ev_type = str(body.get("event") or "agent").strip() or "agent"
    host_name = str(body.get("host") or socket.gethostname()).strip()
    ok, detail = send_notification(
        wh,
        title=title,
        message=message,
        event_type=ev_type,
        host=host_name,
        priority=body.get("priority"),
        tags=body.get("tags"),
    )
    try:
        record_event_log([{
            "timestamp": time.time(),
            "event_type": ev_type,
            "alias": host_name,
            "severity": severity_for_event(ev_type, body.get("priority")),
            "title": title,
            "message": message,
            "pushed": bool(ok),
        }])
    except Exception:
        pass
    return jsonify({"ok": ok, "detail": detail}), (200 if ok else 400)


def _inject_live_tailscale_ips(cfg):
    with cache_lock:
        live_ts = {
            h.get("alias"): (h.get("tailscale_ip") or h.get("auto_tailscale_ip") or "")
            for h in cache["data"]
            if h.get("alias")
        }
    out = dict(cfg)
    out["hosts"] = [
        dict(h, tailscale_ip=(h.get("tailscale_ip") or live_ts.get(h.get("alias")) or ""))
        for h in (cfg.get("hosts") or [])
    ]
    agent_cfg = dict(cfg.get("agent_config") or {})
    la = dict(agent_cfg.get("local_agent") or {})
    if not la.get("tailscale_ip") and live_ts.get("localhost"):
        la["tailscale_ip"] = live_ts["localhost"]
    agent_cfg["local_agent"] = la
    out["agent_config"] = agent_cfg
    return out


@app.route("/api/ssh-mesh/probe", methods=["POST"])
def api_ssh_mesh_probe():
    body = request.get_json(silent=True) or {}
    scope = str(body.get("scope") or "master").strip()
    if scope not in ("master", "same_zone", "all"):
        scope = "master"
    source_filter = body.get("sources") if isinstance(body.get("sources"), list) else None
    cfg = _inject_live_tailscale_ips(load_config_payload())
    data = probe_ssh_mesh(cfg, ssh_pool.exec_command, scope=scope, source_filter=source_filter)
    return jsonify(data)


@app.route("/api/ssh-mesh/provision", methods=["POST"])
def api_ssh_mesh_provision():
    body = request.get_json(silent=True) or {}
    pairs = body.get("pairs")
    if not isinstance(pairs, list) or not pairs:
        return jsonify({"ok": False, "error": "pairs list is required"}), 400
    sync_ssh_config = bool(body.get("sync_ssh_config", True))
    cfg = _inject_live_tailscale_ips(load_config_payload())
    res = provision_ssh_trust(cfg, pairs, ssh_pool.exec_command, sync_ssh_config=sync_ssh_config)
    return jsonify(res), (200 if res.get("ok") else 400)
