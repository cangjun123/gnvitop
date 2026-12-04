#!/usr/bin/env python3
"""GPU Monitor - Flask server that reads SSH config and queries remote GPUs."""

import base64
import binascii
import getpass
import hashlib
import hmac
import json
import logging
import math
import os
import re
import shlex
import socket
import subprocess
import time
import threading
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed

from flask import Flask, jsonify, request, Response

# paramiko still references ciphers that newer cryptography releases moved to
# "decrepit"; the resulting import-time warnings are noise for gnvitop users.
warnings.filterwarnings("ignore", message=r".*has been moved to cryptography\.hazmat\.decrepit")
import paramiko

# Silence Paramiko's background Transport thread tracebacks on banner resets / offline hosts
logging.getLogger("paramiko").setLevel(logging.CRITICAL + 1)

from . import __version__
from .dashboard import DASHBOARD_HTML
from .history import HistoryStore
from .prompt_builder import PROMPT_STYLE_PRESETS, normalize_prompt_options

app = Flask(__name__)

SSH_CONFIG_PATH = os.path.expanduser("~/.ssh/config")
SERVER_CONFIG_PATH = os.path.expanduser("~/.gnvitop/servers.json")
SECRET_KEY_PATH = os.path.expanduser("~/.gnvitop/.secret")
RUNTIME_STATE_PATH = os.path.expanduser("~/.gnvitop/runtime.json")
PASSWORD_ENC_PREFIX = "gnv1:"
_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
HISTORY_PATH = os.path.expanduser("~/.gnvitop/history.jsonl")
DEFAULT_PROMPT_EXPORT_PATH = os.path.expanduser("~/.gnvitop/CLUSTER_PROMPT.md")
SSH_CONNECT_TIMEOUT = 12
SSH_TIMEOUT = 45
DEFAULT_DISK_PATH = "~"
DEFAULT_TUNNEL_PORT = 7890
DEFAULT_TRANSFER_NOTE = (
    "同网段机器之间优先使用局域网内网 IP 通过 rsync 高速传输；"
    "跨 Tailscale 网段或临时租用服务器严禁直接跨网段传大权重/大数据集，"
    "统一通过 ModelScope 仓库中转，SSH/Tailscale 仅传输代码、日志与轻量评估结果。"
)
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
DEFAULT_METRICS = {
    "gpu": True,
    "cpu": True,
    "memory": True,
    "disk": True,
}

# ── nvidia-smi queries ────────────────────────────────────────────────────────
_GPU_QUERY = (
    "nvidia-smi --query-gpu=index,name,memory.total,memory.used,memory.free,"
    "utilization.gpu,temperature.gpu,power.draw,power.limit,fan.speed "
    "--format=csv,noheader,nounits 2>/dev/null"
)
_PROC_QUERY = (
    "nvidia-smi pmon -c 1 -s m 2>/dev/null | tail -n +3"
    " | while read -r gpu pid type mem cmd; do"
    ' if [ -n "$pid" ] && [ "$pid" != "-" ]; then'
    ' [ "$mem" = "-" ] && mem=0;'
    ' user=$(stat -c "%U" "/proc/$pid" 2>/dev/null);'
    ' if [ -z "$user" ] || [ "$user" = "UNKNOWN" ]; then'
    ' user=$(ps -o user= -p "$pid" 2>/dev/null | tr -d " ");'
    " fi;"
    ' etimes=$(ps -o etimes= -p "$pid" 2>/dev/null | tr -d " ");'
    ' fullcmd=$(ps -ww -o args= -p "$pid" 2>/dev/null | head -n 1 | tr "\\r\\n\\t" "   ");'
    ' [ -z "$fullcmd" ] && fullcmd=$(ps -o comm= -p "$pid" 2>/dev/null | tr -d " ");'
    ' [ -z "$fullcmd" ] && fullcmd="$cmd";'
    ' printf "%s,%s,%s,%s,%s,%s\\n" "$pid" "$gpu" "$mem" "$user" "${etimes:-0}" "$fullcmd";'
    " fi; done"
)

# ── TPU queries (Google Cloud TPU) ───────────────────────────────────────────
_TPU_CHIP_QUERY = "ls /dev/accel* 2>/dev/null | wc -l"
_TPU_PROC_QUERY = (
    "{ ps -ww -eo pid=,user:32=,etimes=,comm=,args= 2>/dev/null || ps -eo pid=,user=,etimes=,comm=,args= 2>/dev/null; }"
    " | awk '$4 ~ /python/ {pid=$1; user=$2; et=$3; $1=$2=$3=$4=\"\"; sub(/^[[:space:]]+/, \"\"); printf \"%s,0,0,%s,%s,%s\\n\", pid, user, et, $0}'"
    " | head -10"
)

# ── mx-smi queries (沐曦 MetaX GPUs) ─────────────────────────────────────────
_MX_PROC_QUERY = (
    "mx-smi --show-all-process 2>/dev/null"
    " | grep -E '^\\|[[:space:]]+[0-9]'"
    " | sed 's/|//g'"
    " | awk '{print $1, $2, $NF}'"
    " | while read -r gpu_idx pid mem; do"
    ' if [ -n "$pid" ]; then'
    ' user=$(stat -c "%U" "/proc/$pid" 2>/dev/null);'
    ' if [ -z "$user" ] || [ "$user" = "UNKNOWN" ]; then'
    ' user=$(ps -o user= -p "$pid" 2>/dev/null | tr -d " ");'
    " fi;"
    ' etimes=$(ps -o etimes= -p "$pid" 2>/dev/null | tr -d " ");'
    ' fullcmd=$(ps -ww -o args= -p "$pid" 2>/dev/null | head -n 1 | tr "\\r\\n\\t" "   ");'
    ' printf "%s,%s,%s,%s,%s,%s\\n" "$gpu_idx" "$pid" "$mem" "$user" "${etimes:-0}" "$fullcmd";'
    " fi; done"
)

_UNIFIED_SPLIT = "===GNVITOP_SYS_SPLIT==="

# ── Auto-detect: try nvidia-smi first, fall back to mx-smi ───────────────────
# Output begins with "NVIDIA\n" or "MX\n" so the parser knows which format follows
COMBINED_CMD = (
    "if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then "
    "echo NVIDIA; " + _GPU_QUERY + "; echo '---SEP---'; " + _PROC_QUERY + "; "
    "elif command -v mx-smi >/dev/null 2>&1; then "
    "echo MX; mx-smi 2>/dev/null; echo '---SEP---'; " + _MX_PROC_QUERY + "; "
    "elif ls /dev/accel0 >/dev/null 2>&1; then "
    "echo TPU; " + _TPU_CHIP_QUERY + "; echo '---SEP---'; " + _TPU_PROC_QUERY + "; "
    "fi"
)

SYSTEM_CMD = r"""
read cpu a b c d e f g h i j < /proc/stat
total1=$((a+b+c+d+e+f+g+h+i+j)); idle1=$((d+e))
sleep 0.2
read cpu a b c d e f g h i j < /proc/stat
total2=$((a+b+c+d+e+f+g+h+i+j)); idle2=$((d+e))
dt=$((total2-total1)); di=$((idle2-idle1))
cpu_pct=$(awk -v dt="$dt" -v di="$di" 'BEGIN{ if (dt > 0) printf "%.1f", (1 - di/dt) * 100; else printf "0.0" }')
cores=$(getconf _NPROCESSORS_ONLN 2>/dev/null || nproc 2>/dev/null || echo 0)
read load1 load5 load15 rest < /proc/loadavg
mem_total=$(awk '/^MemTotal:/ {printf "%.0f", $2*1024}' /proc/meminfo)
mem_avail=$(awk '/^MemAvailable:/ {printf "%.0f", $2*1024}' /proc/meminfo)
mem_used=$((mem_total-mem_avail))
mem_pct=$(awk -v used="$mem_used" -v total="$mem_total" 'BEGIN{ if (total > 0) printf "%.1f", used/total*100; else printf "0.0" }')
json_escape() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'; }
configured_disk_path="${GNVITOP_DISK_PATH:-~}"
home_dir=$(cd ~ 2>/dev/null && pwd || echo "$HOME")
case "$configured_disk_path" in
  ""|"~") disk_path="$home_dir" ;;
  "~/"*) disk_path="${home_dir}/${configured_disk_path#~/}" ;;
  *) disk_path="$configured_disk_path" ;;
esac
disk_line=$(df -B1 -P "$disk_path" 2>/dev/null | tail -1)
disk_total=$(echo "$disk_line" | awk '{print $2}')
disk_used=$(echo "$disk_line" | awk '{print $3}')
disk_free=$(echo "$disk_line" | awk '{print $4}')
disk_mount=$(echo "$disk_line" | awk '{print $6}')
[ -z "$disk_total" ] && disk_total=0
[ -z "$disk_used" ] && disk_used=0
[ -z "$disk_free" ] && disk_free=0
[ -z "$disk_mount" ] && disk_mount="$disk_path"
disk_pct=$(awk -v used="$disk_used" -v total="$disk_total" 'BEGIN{ if (total > 0) printf "%.1f", used/total*100; else printf "0.0" }')
disk_mount_json=$(json_escape "$disk_mount")
disk_path_json=$(json_escape "$disk_path")
ts_ip=$(tailscale ip -4 2>/dev/null | head -n 1 | tr -d ' \r\n')
if [ -z "$ts_ip" ] && command -v ip >/dev/null 2>&1; then
  ts_ip=$(ip -4 -o addr show dev tailscale0 2>/dev/null | awk '{split($4,a,"/"); print a[1]; exit}')
fi
ts_ip_json=$(json_escape "$ts_ip")
printf '{"cpu":{"usage_pct":%s,"cores":%s,"load1":%s,"load5":%s,"load15":%s},"memory":{"total_bytes":%s,"used_bytes":%s,"available_bytes":%s,"usage_pct":%s},"disk":{"mount":"%s","path":"%s","total_bytes":%s,"used_bytes":%s,"free_bytes":%s,"usage_pct":%s},"tailscale_ip":"%s"}\n' "$cpu_pct" "$cores" "$load1" "$load5" "$load15" "$mem_total" "$mem_used" "$mem_avail" "$mem_pct" "$disk_mount_json" "$disk_path_json" "$disk_total" "$disk_used" "$disk_free" "$disk_pct" "$ts_ip_json"
"""

CURRENT_USER = getpass.getuser()

# System users to filter out from GPU process list
SYSTEM_USERS = frozenset({
    "root", "gdm", "lightdm", "sddm", "nvidia-persistenced",
    "Xorg", "gnome-shell",
})

cache = {"data": [], "last_update": 0}
cache_lock = threading.Lock()
CACHE_TTL = 30
_config_version = 0
history_lock = threading.Lock()
_history_store = None

# Background refresh state
_bg_refresh_running = False
_bg_refresh_lock = threading.Lock()
_on_refresh_callbacks = []


def register_refresh_callback(fn):
    """Register a callback(results, config_payload) invoked after full refresh passes."""
    if fn not in _on_refresh_callbacks:
        _on_refresh_callbacks.append(fn)


def parse_ssh_config(path):
    """Parse ~/.ssh/config and return a list of hosts."""
    hosts = []
    current = None

    if not os.path.exists(path):
        return hosts

    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            key_match = re.match(r"^(\w+)\s+(.+)$", line)
            if not key_match:
                continue

            key, value = key_match.group(1), key_match.group(2)

            if key.lower() == "host":
                if "*" in value or "?" in value:
                    current = None
                    continue
                current = {
                    "alias": value,
                    "hostname": None,
                    "user": None,
                    "port": 22,
                    "identity_file": None,
                    "proxy_jump": None,
                    "proxy_command": None,
                }
                hosts.append(current)
            elif current is not None:
                if key.lower() == "hostname":
                    current["hostname"] = value
                elif key.lower() == "user":
                    current["user"] = value
                elif key.lower() == "port":
                    current["port"] = int(value)
                elif key.lower() == "identityfile":
                    current["identity_file"] = os.path.expanduser(value)
                elif key.lower() == "proxyjump":
                    # Take only the first jump host (chained jumps not supported)
                    current["proxy_jump"] = value.split(",")[0].strip()
                elif key.lower() == "proxycommand":
                    current["proxy_command"] = value

    return hosts


def _normalize_disk_path(disk_path):
    value = str(disk_path or "").strip()
    return value or DEFAULT_DISK_PATH


def _clamp_port(value, default=22):
    try:
        port = int(value or default)
    except (TypeError, ValueError):
        port = default
    return min(max(port, 1), 65535)


def _normalize_allowed_gpus(value):
    """Normalize allowed GPU indices: None means all GPUs allowed; [] means none."""
    if value is None or value == "all":
        return None
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped or stripped.lower() == "all":
            return None
        items = re.split(r"[,\s]+", stripped)
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        return None
    indices = set()
    for item in items:
        s = str(item).strip()
        if s.isdigit():
            idx = int(s)
            if 0 <= idx <= 128:
                indices.add(idx)
    return sorted(indices)


_VALID_EGRESS_MODES = frozenset({"direct", "zone_proxy", "peer_proxy", "tunnel", "custom_proxy"})


def _normalize_host_config(host, default_disk_path=DEFAULT_DISK_PATH, default_metrics=None):
    """Return a sanitized host config dict with stable keys."""
    alias = str(host.get("alias") or "").strip()
    hostname = str(host.get("hostname") or alias).strip()
    if not alias:
        alias = hostname
    port = _clamp_port(host.get("port"), 22)
    tunnel_port = _clamp_port(host.get("tunnel_port"), DEFAULT_TUNNEL_PORT)
    identity_file = host.get("identity_file") or None
    if identity_file:
        identity_file = os.path.expanduser(str(identity_file))
    host_metrics = host.get("metrics")
    tunnel_enabled = bool(host.get("tunnel_enabled", False))
    raw_egress = str(host.get("egress_mode") or "").strip()
    if raw_egress in _VALID_EGRESS_MODES:
        egress_mode = raw_egress
    else:
        egress_mode = "tunnel" if tunnel_enabled else "direct"
    return {
        "alias": alias,
        "hostname": hostname,
        "user": str(host.get("user") or "").strip() or None,
        "port": port,
        "identity_file": identity_file,
        "password": host.get("password") or None,
        "proxy_jump": str(host.get("proxy_jump") or "").strip() or None,
        "proxy_command": str(host.get("proxy_command") or "").strip() or None,
        "enabled": bool(host.get("enabled", True)),
        "disk_path": _normalize_disk_path(host.get("disk_path", default_disk_path)),
        "metrics": _normalize_metrics(host_metrics if host_metrics is not None else default_metrics),
        "tunnel_enabled": tunnel_enabled,
        "tunnel_port": tunnel_port,
        # Agent & topology metadata
        "zone": str(host.get("zone") or "").strip(),
        "lan_ip": str(host.get("lan_ip") or "").strip(),
        "tailscale_ip": str(host.get("tailscale_ip") or "").strip(),
        "egress_mode": egress_mode,
        "egress_peer": str(host.get("egress_peer") or "").strip(),
        "egress_port": _clamp_port(host.get("egress_port"), DEFAULT_TUNNEL_PORT),
        "egress_proxy_url": str(host.get("egress_proxy_url") or "").strip(),
        "python_env": str(host.get("python_env") or "").strip(),
        "workdir": str(host.get("workdir") or "").strip(),
        "is_ephemeral": bool(host.get("is_ephemeral", False)),
        "expires_at": str(host.get("expires_at") or "").strip(),
        "agent_enabled": bool(host.get("agent_enabled", True)),
        "allowed_gpus": _normalize_allowed_gpus(host.get("allowed_gpus")),
        "agent_note": str(host.get("agent_note") or "").strip(),
    }


def _dedupe_hosts(hosts, default_disk_path=DEFAULT_DISK_PATH, default_metrics=None):
    deduped = []
    seen = set()
    for host in hosts:
        if not isinstance(host, dict):
            continue
        normalized = _normalize_host_config(host, default_disk_path, default_metrics)
        alias = normalized["alias"]
        if not alias or alias in seen:
            continue
        seen.add(alias)
        deduped.append(normalized)
    return deduped


def _normalize_metrics(metrics):
    source = metrics if isinstance(metrics, dict) else {}
    return {key: bool(source.get(key, default)) for key, default in DEFAULT_METRICS.items()}


def _normalize_zones(zones):
    if not isinstance(zones, list):
        return []
    result = []
    seen = set()
    for z in zones:
        if not isinstance(z, dict):
            continue
        name = str(z.get("name") or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        conn = str(z.get("connectivity") or "lan").strip()
        if conn not in ("lan", "tailscale", "public"):
            conn = "lan"
        result.append({
            "name": name,
            "connectivity": conn,
            "proxy_host": str(z.get("proxy_host") or "").strip(),
            "proxy_port": _clamp_port(z.get("proxy_port"), DEFAULT_TUNNEL_PORT),
            "proxy_url": str(z.get("proxy_url") or "").strip(),
            "note": str(z.get("note") or "").strip(),
        })
    return result


def _normalize_local_agent(cfg):
    src = cfg if isinstance(cfg, dict) else {}
    raw_egress = str(src.get("egress_mode") or "direct").strip()
    return {
        "zone": str(src.get("zone") or "").strip(),
        "lan_ip": str(src.get("lan_ip") or "").strip(),
        "tailscale_ip": str(src.get("tailscale_ip") or "").strip(),
        "egress_mode": raw_egress if raw_egress in _VALID_EGRESS_MODES else "direct",
        "egress_peer": str(src.get("egress_peer") or "").strip(),
        "egress_port": _clamp_port(src.get("egress_port"), DEFAULT_TUNNEL_PORT),
        "egress_proxy_url": str(src.get("egress_proxy_url") or "").strip(),
        "python_env": str(src.get("python_env") or "").strip(),
        "workdir": str(src.get("workdir") or "").strip(),
        "agent_enabled": bool(src.get("agent_enabled", False)),
        "allowed_gpus": _normalize_allowed_gpus(src.get("allowed_gpus")),
        "agent_note": str(src.get("agent_note") or "").strip(),
    }


def _normalize_agent_config(cfg):
    src = cfg if isinstance(cfg, dict) else {}
    presets = []
    seen_ids = set()
    raw_presets = src.get("presets") if isinstance(src.get("presets"), list) else []
    for idx, p in enumerate(raw_presets):
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or p.get("name") or f"preset-{idx + 1}").strip()
        name = str(p.get("name") or pid).strip()
        if not pid or pid in seen_ids:
            continue
        seen_ids.add(pid)
        enabled_hosts = None
        if isinstance(p.get("enabled_hosts"), list):
            enabled_hosts = [str(a).strip() for a in p["enabled_hosts"] if str(a).strip()]
        host_gpus = {}
        if isinstance(p.get("host_gpus"), dict):
            for k, v in p["host_gpus"].items():
                alias = str(k).strip()
                if alias:
                    host_gpus[alias] = _normalize_allowed_gpus(v)
        preset_prompt_opts = None
        if isinstance(p.get("prompt_options"), dict):
            preset_prompt_opts = normalize_prompt_options(p["prompt_options"])
            preset_prompt_opts["override_global"] = bool(p["prompt_options"].get("override_global", False))
        presets.append({
            "id": pid,
            "name": name,
            "task_note": str(p.get("task_note") or "").strip(),
            "enabled_hosts": enabled_hosts,
            "host_gpus": host_gpus,
            "prompt_options": preset_prompt_opts,
        })
    auto_path = str(src.get("auto_export_path") or "").strip()
    if auto_path:
        auto_path = os.path.expanduser(auto_path)
    else:
        auto_path = DEFAULT_PROMPT_EXPORT_PATH
    transfer_note = (
        str(src["transfer_note"])
        if "transfer_note" in src and src["transfer_note"] is not None
        else DEFAULT_TRANSFER_NOTE
    )
    return {
        "master_host": str(src.get("master_host") or "localhost").strip(),
        "master_zone": str(src.get("master_zone") or "").strip(),
        "modelscope_repo": str(src.get("modelscope_repo") or "").strip(),
        "transfer_note": transfer_note,
        "extra_rules": str(src.get("extra_rules") or "").strip(),
        "include_notify_cmd": bool(src.get("include_notify_cmd", True)),
        "auto_export_enabled": bool(src.get("auto_export_enabled", True)),
        "auto_export_path": auto_path,
        "active_preset": str(src.get("active_preset") or "default").strip(),
        "presets": presets,
        "local_agent": _normalize_local_agent(src.get("local_agent")),
        "prompt_options": normalize_prompt_options(src.get("prompt_options")),
    }


def _normalize_webhook_config(cfg):
    src = cfg if isinstance(cfg, dict) else {}
    provider = str(src.get("provider") or "ntfy").strip()
    if provider not in ("ntfy", "webhook"):
        provider = "ntfy"
    auth_type = str(src.get("ntfy_auth_type") or "none").strip()
    if auth_type not in ("none", "token", "basic"):
        auth_type = "none"
    try:
        priority = min(max(int(src.get("ntfy_priority") or 3), 1), 5)
    except (TypeError, ValueError):
        priority = 3
    try:
        cooldown = max(float(src.get("cooldown_minutes") if src.get("cooldown_minutes") is not None else 30), 0.0)
    except (TypeError, ValueError):
        cooldown = 30.0
    try:
        confirm_samples = min(max(int(src.get("confirm_samples") or 2), 1), 20)
    except (TypeError, ValueError):
        confirm_samples = 2

    ev = src.get("events") if isinstance(src.get("events"), dict) else {}
    try:
        disk_low_gb = max(float(ev.get("disk_low_gb") if ev.get("disk_low_gb") is not None else 20.0), 0.1)
    except (TypeError, ValueError):
        disk_low_gb = 20.0
    try:
        gpu_overheat_c = min(max(float(ev.get("gpu_overheat_c") if ev.get("gpu_overheat_c") is not None else 85.0), 40.0), 120.0)
    except (TypeError, ValueError):
        gpu_overheat_c = 85.0
    try:
        ephemeral_warn_hours = max(float(ev.get("ephemeral_warn_hours") if ev.get("ephemeral_warn_hours") is not None else 2.0), 0.1)
    except (TypeError, ValueError):
        ephemeral_warn_hours = 2.0
    try:
        gpu_hang_minutes = max(float(ev.get("gpu_hang_minutes") if ev.get("gpu_hang_minutes") is not None else 20.0), 1.0)
    except (TypeError, ValueError):
        gpu_hang_minutes = 20.0

    raw_headers = src.get("webhook_headers")
    headers = {}
    if isinstance(raw_headers, dict):
        for k, v in raw_headers.items():
            ks = str(k).strip()
            if ks:
                headers[ks] = str(v)

    watched_hosts = []
    if isinstance(ev.get("watched_hosts"), list):
        watched_hosts = [str(a).strip() for a in ev["watched_hosts"] if str(a).strip()]

    return {
        "enabled": bool(src.get("enabled", False)),
        "provider": provider,
        "ntfy_server": str(src.get("ntfy_server") or "https://ntfy.sh").strip().rstrip("/"),
        "ntfy_topic": str(src.get("ntfy_topic") or "").strip().lstrip("/"),
        "ntfy_auth_type": auth_type,
        "ntfy_username": str(src.get("ntfy_username") or "").strip(),
        "ntfy_password": src.get("ntfy_password") or None,
        "ntfy_token": src.get("ntfy_token") or None,
        "ntfy_priority": priority,
        "ntfy_tags": str(src.get("ntfy_tags") if src.get("ntfy_tags") is not None else "computer,bell").strip(),
        "webhook_url": str(src.get("webhook_url") or "").strip(),
        "webhook_headers": headers,
        "webhook_template": str(src.get("webhook_template") or "").strip(),
        "cooldown_minutes": cooldown,
        "confirm_samples": confirm_samples,
        "events": {
            "gpu_idle": bool(ev.get("gpu_idle", True)),
            "gpu_idle_watched_only": bool(ev.get("gpu_idle_watched_only", False)),
            "gpu_idle_allowed_only": bool(ev.get("gpu_idle_allowed_only", True)),
            "watched_hosts": watched_hosts,
            "host_offline": bool(ev.get("host_offline", True)),
            "host_recover": bool(ev.get("host_recover", True)),
            "disk_low": bool(ev.get("disk_low", True)),
            "disk_low_gb": disk_low_gb,
            "gpu_overheat": bool(ev.get("gpu_overheat", False)),
            "gpu_overheat_c": gpu_overheat_c,
            "ephemeral_expiring": bool(ev.get("ephemeral_expiring", True)),
            "ephemeral_warn_hours": ephemeral_warn_hours,
            "gpu_hang": bool(ev.get("gpu_hang", True)),
            "gpu_hang_minutes": gpu_hang_minutes,
        },
    }


def public_webhook_config(cfg):
    """Expose webhook config to UI without raw secrets."""
    data = dict(_normalize_webhook_config(cfg))
    data["has_ntfy_password"] = bool(data.get("ntfy_password"))
    data["has_ntfy_token"] = bool(data.get("ntfy_token"))
    data.pop("ntfy_password", None)
    data.pop("ntfy_token", None)
    return data


def _load_secret_key():
    """Load (or create) the local key file used to encrypt stored passwords."""
    try:
        with open(SECRET_KEY_PATH, "rb") as f:
            key = f.read()
        if len(key) >= 32:
            return key
    except OSError:
        pass
    key = os.urandom(32)
    os.makedirs(os.path.dirname(SECRET_KEY_PATH), exist_ok=True)
    with open(SECRET_KEY_PATH, "wb") as f:
        f.write(key)
    try:
        os.chmod(SECRET_KEY_PATH, 0o600)
    except OSError:
        pass
    return key


def _encrypt_password(plain):
    """Encrypt a password for at-rest storage (stdlib-only, local key file)."""
    if not plain or plain.startswith(PASSWORD_ENC_PREFIX):
        return plain
    key = _load_secret_key()
    data = plain.encode("utf-8")
    nonce = os.urandom(16)
    stream = hashlib.pbkdf2_hmac("sha256", key, nonce, 1000, dklen=len(data))
    ciphertext = bytes(a ^ b for a, b in zip(data, stream))
    tag = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
    return (
        PASSWORD_ENC_PREFIX
        + base64.urlsafe_b64encode(nonce).decode() + ":"
        + base64.urlsafe_b64encode(ciphertext).decode() + ":"
        + base64.urlsafe_b64encode(tag).decode()
    )


def _decrypt_password(token):
    """Decrypt a stored password token; returns None if it cannot be recovered.

    Non-token input (plaintext from imports) is passed through unchanged.
    """
    if not token or not token.startswith(PASSWORD_ENC_PREFIX):
        return token or None
    try:
        _, nonce_b64, ciphertext_b64, tag_b64 = token.split(":")
        nonce = base64.urlsafe_b64decode(nonce_b64)
        ciphertext = base64.urlsafe_b64decode(ciphertext_b64)
        tag = base64.urlsafe_b64decode(tag_b64)
    except (ValueError, binascii.Error):
        return None
    key = _load_secret_key()
    expected = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(expected, tag):
        return None
    stream = hashlib.pbkdf2_hmac("sha256", key, nonce, 1000, dklen=len(ciphertext))
    return bytes(a ^ b for a, b in zip(ciphertext, stream)).decode("utf-8", errors="replace")


def _config_payload(
    hosts,
    monitor_local=True,
    metrics=None,
    local_disk_path=DEFAULT_DISK_PATH,
    zones=None,
    agent_config=None,
    webhook_config=None,
    open_browser=True,
):
    normalized_metrics = _normalize_metrics(metrics)
    return {
        "version": 2,
        "imported_from_ssh": True,
        "ssh_config_path": SSH_CONFIG_PATH,
        "monitor_local": bool(monitor_local),
        "open_browser": bool(open_browser),
        "metrics": normalized_metrics,
        "local_disk_path": _normalize_disk_path(local_disk_path),
        "hosts": _dedupe_hosts(hosts, default_metrics=normalized_metrics),
        "zones": _normalize_zones(zones or []),
        "agent_config": _normalize_agent_config(agent_config),
        "webhook_config": _normalize_webhook_config(webhook_config),
    }


def _read_raw_config_file():
    if not os.path.exists(SERVER_CONFIG_PATH):
        return {}
    try:
        with open(SERVER_CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_server_config(
    hosts,
    monitor_local=True,
    metrics=None,
    local_disk_path=DEFAULT_DISK_PATH,
    zones=None,
    agent_config=None,
    webhook_config=None,
    open_browser=None,
):
    # Preserve extended sections if a caller uses the legacy 4-argument signature.
    if zones is None or agent_config is None or webhook_config is None or open_browser is None:
        existing_raw = _read_raw_config_file()
        if zones is None:
            zones = existing_raw.get("zones", [])
        if agent_config is None:
            agent_config = existing_raw.get("agent_config")
        if open_browser is None:
            open_browser = existing_raw.get("open_browser", True)
        if webhook_config is None:
            raw_wh = existing_raw.get("webhook_config") or {}
            if isinstance(raw_wh, dict):
                raw_wh = dict(raw_wh)
                if raw_wh.get("ntfy_password"):
                    raw_wh["ntfy_password"] = _decrypt_password(raw_wh["ntfy_password"])
                if raw_wh.get("ntfy_token"):
                    raw_wh["ntfy_token"] = _decrypt_password(raw_wh["ntfy_token"])
            webhook_config = raw_wh

    payload = _config_payload(
        hosts,
        monitor_local,
        metrics,
        local_disk_path,
        zones=zones,
        agent_config=agent_config,
        webhook_config=webhook_config,
        open_browser=open_browser,
    )
    disk_payload = json.loads(json.dumps(payload))
    for host in disk_payload["hosts"]:
        # Never write passwords to disk in plaintext.
        host["password"] = _encrypt_password(host.get("password"))
    wh_disk = disk_payload.get("webhook_config") or {}
    if wh_disk.get("ntfy_password"):
        wh_disk["ntfy_password"] = _encrypt_password(wh_disk.get("ntfy_password"))
    if wh_disk.get("ntfy_token"):
        wh_disk["ntfy_token"] = _encrypt_password(wh_disk.get("ntfy_token"))

    os.makedirs(os.path.dirname(SERVER_CONFIG_PATH), exist_ok=True)
    with open(SERVER_CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(disk_payload, f, indent=2, ensure_ascii=False)
    return payload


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
    for h in hosts:
        if isinstance(h, dict) and h.get("password"):
            h["password"] = _decrypt_password(h["password"])
    return save_server_config(
        hosts,
        monitor_local,
        metrics,
        local_disk_path,
        zones=payload.get("zones", []),
        agent_config=payload.get("agent_config"),
        webhook_config=wh,
        open_browser=payload.get("open_browser", True),
    )


def load_config_payload():
    """Load full managed config payload, importing ~/.ssh/config on first run."""
    if not os.path.exists(SERVER_CONFIG_PATH):
        hosts = parse_ssh_config(SSH_CONFIG_PATH)
        payload = _config_payload(
            hosts,
            monitor_local=True,
            metrics=DEFAULT_METRICS,
            local_disk_path=DEFAULT_DISK_PATH,
        )
        save_server_config(
            payload["hosts"],
            payload["monitor_local"],
            payload["metrics"],
            payload["local_disk_path"],
            zones=payload["zones"],
            agent_config=payload["agent_config"],
            webhook_config=payload["webhook_config"],
        )
        return payload

    data = _read_raw_config_file()
    legacy_disk_path = data.get("disk_path", DEFAULT_DISK_PATH)
    local_disk_path = data.get("local_disk_path", legacy_disk_path)
    metrics = _normalize_metrics(data.get("metrics"))
    hosts = _dedupe_hosts(
        data.get("hosts", []),
        default_disk_path=legacy_disk_path,
        default_metrics=metrics,
    )
    for host in hosts:
        if host.get("password"):
            # Decrypt into memory for use; returns None if unrecoverable.
            host["password"] = _decrypt_password(host["password"])

    raw_wh = data.get("webhook_config") if isinstance(data.get("webhook_config"), dict) else {}
    wh = _normalize_webhook_config(raw_wh)
    if wh.get("ntfy_password"):
        wh["ntfy_password"] = _decrypt_password(wh["ntfy_password"])
    if wh.get("ntfy_token"):
        wh["ntfy_token"] = _decrypt_password(wh["ntfy_token"])

    return {
        "version": data.get("version", 2),
        "imported_from_ssh": data.get("imported_from_ssh", True),
        "ssh_config_path": data.get("ssh_config_path", SSH_CONFIG_PATH),
        "monitor_local": bool(data.get("monitor_local", True)),
        "open_browser": bool(data.get("open_browser", True)),
        "metrics": metrics,
        "local_disk_path": _normalize_disk_path(local_disk_path),
        "hosts": hosts,
        "zones": _normalize_zones(data.get("zones", [])),
        "agent_config": _normalize_agent_config(data.get("agent_config")),
        "webhook_config": wh,
    }


def load_server_config():
    """Load managed server config, importing ~/.ssh/config on first run."""
    return load_config_payload()["hosts"]


def get_monitor_local():
    return load_config_payload()["monitor_local"]


def get_metric_config():
    return load_config_payload()["metrics"]


def get_local_disk_path_config():
    return load_config_payload()["local_disk_path"]


def _host_endpoint_key(host):
    normalized = _normalize_host_config(host)
    hostname = (normalized.get("hostname") or normalized.get("alias") or "").lower()
    return f"{hostname}:{normalized.get('port', 22)}"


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

    existing = load_server_config()
    endpoints = {_host_endpoint_key(h) for h in existing}
    merged = existing + [h for h in imported if _host_endpoint_key(h) not in endpoints]
    save_server_config(merged, monitor_local, metrics, local_disk_path)
    return merged


def public_host_config(host):
    """Expose config to UI. Password is intentionally not returned."""
    data = dict(_normalize_host_config(host))
    data["has_password"] = bool(data.get("password"))
    data.pop("password", None)
    return data


def _invalidate_cache():
    """Mark cache stale without clearing it.

    Keeping the previous data means /api/gpus keeps returning a full host
    list (with stale readings) until the background refresh lands, instead
    of an empty list that would blank the dashboard.
    """
    with cache_lock:
        cache["last_update"] = 0


def _parse_combined_output(output):
    """Split combined command output into (gpu_part, proc_part, vendor).

    Output may begin with 'NVIDIA', 'MX', or 'TPU' to indicate accelerator vendor.
    Returns vendor as one of: 'nvidia', 'mx', 'tpu'.
    """
    vendor = "nvidia"
    lines = output.split("\n")
    if lines and lines[0].strip() == "MX":
        vendor = "mx"
        output = "\n".join(lines[1:])
    elif lines and lines[0].strip() == "NVIDIA":
        output = "\n".join(lines[1:])
    elif lines and lines[0].strip() == "TPU":
        vendor = "tpu"
        output = "\n".join(lines[1:])

    if "---SEP---" in output:
        gpu_part, proc_part = output.split("---SEP---", 1)
    else:
        gpu_part, proc_part = output, ""
    return gpu_part.strip(), proc_part.strip(), vendor


def _nonneg_float(value, digits=1):
    num = _as_float(value)
    if num is None or num < 0:
        return None
    return round(num, digits)


def _build_gpus(gpu_part):
    """Parse GPU stats section into a list of GPU dicts (supports 7-col and 10-col CSV)."""
    gpus = []
    for line in gpu_part.split("\n"):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 7:
            mem_total = float(parts[2])
            mem_used = float(parts[3])
            mem_free = float(parts[4])
            # nvidia-smi reports unsupported readings as "[N/A]"; keep the GPU
            # visible and mark the reading unknown (None) instead of failing.
            utilization = _as_float(parts[5])
            power_draw = _nonneg_float(parts[7], 1) if len(parts) > 7 else None
            power_limit = _nonneg_float(parts[8], 1) if len(parts) > 8 else None
            fan_speed = _nonneg_float(parts[9], 1) if len(parts) > 9 else None
            gpus.append({
                "index": int(parts[0]),
                "name": parts[1],
                "memory_total_mb": mem_total,
                "memory_used_mb": mem_used,
                "memory_free_mb": mem_free,
                "memory_usage_pct": round(mem_used / mem_total * 100, 1) if mem_total > 0 else 0,
                "gpu_utilization_pct": utilization,
                "temperature_c": _as_float(parts[6]),
                "power_draw_w": power_draw,
                "power_limit_w": power_limit,
                "fan_speed_pct": fan_speed,
                "processes": [],
            })
    return gpus


def _build_mx_gpus(output):
    """Parse default mx-smi table output into GPU dicts.

    Each GPU occupies two adjacent table rows, e.g.:
      | 0       MetaX C500  Off | 0000:0e:00.0 | 0%  Native |
      | 36C  56W / 350W  P0     | 858/65536 MiB | Available  |
    """
    gpus = []
    lines = output.split("\n")
    # Row 1: index, name, utilisation
    row1_re = re.compile(
        r"\|\s*(\d+)\s+([\w ]+?)\s+(?:Off|On)\s*\|[^|]+\|\s*(\d+)%"
    )
    # Row 2: temperature, optional power cell, mem_used / mem_total MiB
    row2_re = re.compile(
        r"\|\s*(\d+(?:\.\d+)?)C\s+([^|]*)\|\s*(\d+)/(\d+)\s+MiB"
    )
    power_re = re.compile(r"(\d+(?:\.\d+)?)\s*W\s*/\s*(\d+(?:\.\d+)?)\s*W", re.IGNORECASE)
    i = 0
    while i < len(lines):
        m1 = row1_re.search(lines[i])
        if m1 and i + 1 < len(lines):
            m2 = row2_re.search(lines[i + 1])
            if m2:
                mem_used = float(m2.group(3))
                mem_total = float(m2.group(4))
                pm = power_re.search(m2.group(2) or "")
                power_draw = round(float(pm.group(1)), 1) if pm else None
                power_limit = round(float(pm.group(2)), 1) if pm else None
                gpus.append({
                    "index": int(m1.group(1)),
                    "name": m1.group(2).strip(),
                    "memory_total_mb": mem_total,
                    "memory_used_mb": mem_used,
                    "memory_free_mb": mem_total - mem_used,
                    "memory_usage_pct": round(mem_used / mem_total * 100, 1) if mem_total > 0 else 0,
                    "gpu_utilization_pct": float(m1.group(3)),
                    "temperature_c": float(m2.group(1)),
                    "power_draw_w": power_draw,
                    "power_limit_w": power_limit,
                    "fan_speed_pct": None,
                    "processes": [],
                })
                i += 2
                continue
        i += 1
    return gpus


def _parse_elapsed_and_cmd(tail_parts):
    """Extract (elapsed_seconds, command) from trailing CSV parts (5-col legacy or 6-col)."""
    if not tail_parts:
        return None, ""
    if len(tail_parts) >= 2 and tail_parts[0].strip().isdigit():
        return int(tail_parts[0].strip()), tail_parts[1].strip()[:300]
    return None, ",".join(tail_parts).strip()[:300]


def _attach_mx_processes(gpus, proc_output):
    """Parse mx-smi process output (gpu_idx,pid,mem,user[,etimes,cmd]) and attach to GPUs."""
    gpu_by_index = {g["index"]: g for g in gpus}
    for line in proc_output.split("\n"):
        if not line.strip():
            continue
        parts = line.split(",", 5)
        if len(parts) >= 4 and parts[0].strip().isdigit() and parts[1].strip().isdigit():
            user = parts[3].strip() or "unknown"
            if user in SYSTEM_USERS:
                continue
            gpu_idx = int(parts[0].strip())
            elapsed_s, full_cmd = _parse_elapsed_and_cmd(parts[4:])
            proc = {
                "pid": int(parts[1].strip()),
                "gpu_memory_mb": float(parts[2].strip()) if parts[2].strip() else 0,
                "user": user,
                "elapsed_seconds": elapsed_s,
                "command": full_cmd,
            }
            if gpu_idx in gpu_by_index:
                gpu_by_index[gpu_idx]["processes"].append(proc)


# ── TPU helpers ───────────────────────────────────────────────────────────────
_TPU_HBM_MB_PER_CHIP = {
    "v4": 32 * 1024,   # 32 GB HBM
    "v5e": 16 * 1024,  # 16 GB HBM
    "v6e": 32 * 1024,  # 32 GB HBM
}
_TPU_DEFAULT_HBM_MB = 32 * 1024


def _build_tpu_gpus(chip_count_output):
    """Build GPU-like dicts for each TPU chip.
    Memory is known spec; utilization is unknown until torch_xla is installed.
    Uses -1 as sentinel for 'unknown' in numeric fields.
    """
    try:
        num_chips = int(chip_count_output.strip().split()[0])
    except (ValueError, IndexError):
        num_chips = 4  # default for *-8 node
    hbm_mb = _TPU_DEFAULT_HBM_MB
    return [
        {
            "index": i,
            "name": "Google TPU v4",
            "memory_total_mb": hbm_mb,
            "memory_used_mb": -1,   # unknown without torch_xla
            "memory_free_mb": -1,
            "memory_usage_pct": -1,
            "gpu_utilization_pct": -1,
            "temperature_c": -1,
            "power_draw_w": None,
            "power_limit_w": None,
            "fan_speed_pct": None,
            "processes": [],
        }
        for i in range(num_chips)
    ]


def _attach_tpu_processes(gpus, proc_output):
    """Attach running Python processes to chip 0 (can't determine per-chip assignment)."""
    if not gpus or not proc_output.strip():
        return
    for line in proc_output.strip().split("\n"):
        parts = line.split(",", 5)
        if len(parts) < 4:
            continue
        try:
            pid = int(parts[0].strip())
        except ValueError:
            continue
        user = parts[3].strip() if len(parts) > 3 and parts[3].strip() else "unknown"
        if user in SYSTEM_USERS:
            continue
        elapsed_s, full_cmd = _parse_elapsed_and_cmd(parts[4:])
        proc = {
            "pid": pid,
            "gpu_memory_mb": 0,
            "user": user,
            "elapsed_seconds": elapsed_s,
            "command": full_cmd,
        }
        gpus[0]["processes"].append(proc)


def _filter_system_metrics(system, metrics):
    if not system:
        return {}
    filtered = {}
    if metrics.get("cpu") and "cpu" in system:
        filtered["cpu"] = system["cpu"]
    if metrics.get("memory") and "memory" in system:
        filtered["memory"] = system["memory"]
    if metrics.get("disk") and "disk" in system:
        filtered["disk"] = system["disk"]
    if system.get("tailscale_ip"):
        filtered["tailscale_ip"] = system["tailscale_ip"]
    return filtered


def _parse_system_output(output):
    try:
        data = json.loads(output.strip() or "{}")
    except json.JSONDecodeError:
        return {}
    parsed = {
        key: data[key]
        for key in ("cpu", "memory", "disk")
        if isinstance(data.get(key), dict)
    }
    ts_ip = data.get("tailscale_ip")
    if isinstance(ts_ip, str) and ts_ip.strip():
        parsed["tailscale_ip"] = ts_ip.strip()
    return parsed


def _query_remote_system(client, metrics, disk_path=DEFAULT_DISK_PATH):
    if not (metrics.get("cpu") or metrics.get("memory") or metrics.get("disk")):
        return {}
    command = (
        f"GNVITOP_DISK_PATH={shlex.quote(_normalize_disk_path(disk_path))} "
        f"bash -c {shlex.quote(SYSTEM_CMD)}"
    )
    _, stdout, _ = client.exec_command(command, timeout=SSH_TIMEOUT)
    return _filter_system_metrics(_parse_system_output(stdout.read().decode("utf-8")), metrics)


# ── Windows local helpers (Win32 APIs; no external dependencies) ───────────────
if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    class _FILETIME(ctypes.Structure):
        _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]

    class _MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", wintypes.DWORD),
            ("dwMemoryLoad", wintypes.DWORD),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    def _sample_system_times():
        idle, kernel, user = _FILETIME(), _FILETIME(), _FILETIME()
        if not ctypes.windll.kernel32.GetSystemTimes(
            ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
        ):
            raise OSError("GetSystemTimes failed")
        def value(ft):
            return (ft.hi << 32) | ft.lo
        return value(idle), value(kernel), value(user)

    def _read_local_cpu_windows():
        """CPU usage via GetSystemTimes (load averages don't exist on Windows)."""
        idle1, kernel1, user1 = _sample_system_times()
        time.sleep(0.2)
        idle2, kernel2, user2 = _sample_system_times()
        total = (kernel2 + user2) - (kernel1 + user1)
        idle = idle2 - idle1
        usage = 0 if total <= 0 else (1 - idle / total) * 100
        return {
            "usage_pct": round(usage, 1),
            "cores": os.cpu_count() or 0,
            "load1": None,
            "load5": None,
            "load15": None,
        }

    def _read_local_memory_windows():
        """Memory usage via GlobalMemoryStatusEx."""
        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            raise OSError("GlobalMemoryStatusEx failed")
        total = stat.ullTotalPhys
        available = stat.ullAvailPhys
        used = max(total - available, 0)
        return {
            "total_bytes": total,
            "used_bytes": used,
            "available_bytes": available,
            "usage_pct": round(used / total * 100, 1) if total else 0,
        }

    def _win_task_users():
        """Return a pid -> username map via tasklist (local process owners)."""
        import csv as _csv
        users = {}
        try:
            output = subprocess.run(
                ["tasklist", "/V", "/FO", "CSV", "/NH"],
                capture_output=True, text=True, errors="replace", timeout=60,
                creationflags=_WIN_NO_WINDOW,
            ).stdout
            for line in output.splitlines():
                cols = next(_csv.reader([line]), [])
                if len(cols) > 6 and cols[1].isdigit() and cols[6]:
                    user = cols[6].split("\\")[-1]
                    if user and user not in ("N/A", "暂缺"):
                        users[int(cols[1])] = user
        except Exception:
            pass
        return users

    def _win_pmon_csv(pmon_output):
        """Convert `nvidia-smi pmon` table output to pid,gpu,mem,user,cmd CSV."""
        users = _win_task_users()
        rows = []
        for line in pmon_output.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 4 or not parts[1].isdigit():
                continue
            gpu_idx, pid, mem = parts[0], parts[1], parts[3]
            command = " ".join(parts[4:])
            if not mem.isdigit():
                mem = "0"
            user = users.get(int(pid)) or "unknown"
            rows.append(",".join([pid, gpu_idx, mem, user, command]))
        return "\n".join(rows)

    def _query_local_gpu_windows(result):
        """Windows local GPU query: call nvidia-smi directly (no POSIX shell)."""
        try:
            gpu_out = subprocess.run(
                ["nvidia-smi",
                 "--query-gpu=index,name,memory.total,memory.used,memory.free,"
                 "utilization.gpu,temperature.gpu,power.draw,power.limit,fan.speed",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=30,
                creationflags=_WIN_NO_WINDOW,
            ).stdout.strip()
        except FileNotFoundError:
            result["status"] = "no_gpu"
            result["error"] = "nvidia-smi not found"
            return
        except subprocess.TimeoutExpired:
            result["error"] = "nvidia-smi timed out"
            return

        gpus = _build_gpus(gpu_out)
        if not gpus:
            result["status"] = "no_gpu"
            result["error"] = "No supported GPU found (nvidia-smi returned no data)"
            return
        try:
            pmon_out = subprocess.run(
                ["nvidia-smi", "pmon", "-c", "1", "-s", "m"],
                capture_output=True, text=True, timeout=30,
                creationflags=_WIN_NO_WINDOW,
            ).stdout
            _attach_processes(gpus, _win_pmon_csv(pmon_out))
        except Exception:
            pass
        result["gpus"] = gpus
        result["status"] = "ok"


def _read_local_cpu():
    if os.name == "nt":
        return _read_local_cpu_windows()
    with open("/proc/stat", "r") as f:
        parts1 = [int(x) for x in f.readline().split()[1:]]
    time.sleep(0.2)
    with open("/proc/stat", "r") as f:
        parts2 = [int(x) for x in f.readline().split()[1:]]
    idle1 = parts1[3] + (parts1[4] if len(parts1) > 4 else 0)
    idle2 = parts2[3] + (parts2[4] if len(parts2) > 4 else 0)
    total1 = sum(parts1)
    total2 = sum(parts2)
    total_delta = total2 - total1
    idle_delta = idle2 - idle1
    usage = 0 if total_delta <= 0 else (1 - idle_delta / total_delta) * 100
    load1, load5, load15 = os.getloadavg()
    return {
        "usage_pct": round(usage, 1),
        "cores": os.cpu_count() or 0,
        "load1": round(load1, 2),
        "load5": round(load5, 2),
        "load15": round(load15, 2),
    }


def _read_local_memory():
    if os.name == "nt":
        return _read_local_memory_windows()
    vals = {}
    with open("/proc/meminfo", "r") as f:
        for line in f:
            key, rest = line.split(":", 1)
            vals[key] = int(rest.strip().split()[0]) * 1024
    total = vals.get("MemTotal", 0)
    available = vals.get("MemAvailable", 0)
    used = max(total - available, 0)
    return {
        "total_bytes": total,
        "used_bytes": used,
        "available_bytes": available,
        "usage_pct": round(used / total * 100, 1) if total else 0,
    }


def _read_local_disk(disk_path=DEFAULT_DISK_PATH):
    import shutil
    path = os.path.expanduser(_normalize_disk_path(disk_path))
    usage = shutil.disk_usage(path)
    return {
        "mount": path,
        "path": path,
        "total_bytes": usage.total,
        "used_bytes": usage.used,
        "free_bytes": usage.free,
        "usage_pct": round(usage.used / usage.total * 100, 1) if usage.total else 0,
    }


_local_ts_cache = {"ip": "", "ts": 0.0}


def _read_local_tailscale_ip():
    """Auto-detect local Tailscale IPv4 address (cached for 60s)."""
    now = time.time()
    if now - _local_ts_cache["ts"] < 60.0:
        return _local_ts_cache["ip"]
    detected = ""
    candidates = ["tailscale"]
    if os.name == "nt":
        win_ts = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Tailscale", "tailscale.exe")
        if os.path.isfile(win_ts):
            candidates.insert(0, win_ts)
    for exe in candidates:
        try:
            out = subprocess.run(
                [exe, "ip", "-4"],
                capture_output=True, text=True, errors="replace", timeout=2,
                creationflags=_WIN_NO_WINDOW,
            ).stdout.strip()
            first = out.splitlines()[0].strip() if out else ""
            if first and re.match(r"^\d+\.\d+\.\d+\.\d+$", first):
                detected = first
                break
        except Exception:
            continue
    _local_ts_cache["ip"] = detected
    _local_ts_cache["ts"] = now
    return detected


def query_local_system(metrics, disk_path=DEFAULT_DISK_PATH):
    system = {}
    if metrics.get("cpu"):
        try:
            system["cpu"] = _read_local_cpu()
        except Exception:
            pass
    if metrics.get("memory"):
        try:
            system["memory"] = _read_local_memory()
        except Exception:
            pass
    if metrics.get("disk"):
        try:
            system["disk"] = _read_local_disk(disk_path)
        except Exception:
            pass
    ts_ip = _read_local_tailscale_ip()
    if ts_ip:
        system["tailscale_ip"] = ts_ip
    return system


def _win_ssh_exe():
    """Locate Windows' built-in OpenSSH binary, if present."""
    path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                        "System32", "OpenSSH", "ssh.exe")
    return path if os.path.isfile(path) else None


class _NativeSshPipe:
    """Adapter that lets paramiko run over a native `ssh -W host:port` pipe.

    Some corporate VPN clients (observed with CorpLink) drop raw Python
    sockets mid-handshake while letting Windows' native ssh.exe through.
    Tunneling the SSH protocol over ssh.exe's stdio works around that.
    Password auth is fed to ssh.exe via a temp SSH_ASKPASS script.
    """

    def __init__(self, ssh_exe, hostname, port, user, identity_file, password):
        self._closed = False
        self._askpass_path = None
        env = dict(os.environ)
        if password:
            # ssh.exe (8.4+) can be forced to fetch the password from
            # SSH_ASKPASS instead of the tty-less stdin.
            import tempfile
            fd, self._askpass_path = tempfile.mkstemp(suffix=".bat", prefix="gnvitop_askpass_")
            with os.fdopen(fd, "w") as f:
                f.write("@echo " + password.replace("\n", "") + "\r\n")
            env["SSH_ASKPASS"] = self._askpass_path
            env["SSH_ASKPASS_REQUIRE"] = "force"
            env["DISPLAY"] = "gnvitop"
        cmd = [ssh_exe, "-o", "StrictHostKeyChecking=no",
               "-o", f"ConnectTimeout={SSH_CONNECT_TIMEOUT}"]
        if password:
            # BatchMode would disable password auth entirely.
            cmd += ["-o", "NumberOfPasswordPrompts=1", "-o", "PreferredAuthentications=password,keyboard-interactive"]
        else:
            cmd += ["-o", "BatchMode=yes"]
        if identity_file:
            cmd += ["-i", identity_file]
        if user:
            cmd += ["-l", user]
        cmd += ["-W", f"{hostname}:{port}", hostname]
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, env=env, creationflags=_WIN_NO_WINDOW)

    def send(self, data):
        self.proc.stdin.write(data)
        self.proc.stdin.flush()
        return len(data)

    def recv(self, n):
        data = self.proc.stdout.read1(n)
        if not data:
            raise EOFError("native ssh pipe closed")
        return data

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            self.proc.terminate()
        except Exception:
            pass
        if self._askpass_path:
            try:
                os.remove(self._askpass_path)
            except OSError:
                pass

    def settimeout(self, *args):
        pass

    def setblocking(self, *args):
        pass


def _make_ssh_client(hostname, port, user, identity_file, password=None, sock=None):
    """Create and connect a paramiko SSHClient.

    On Windows, if the direct TCP connection fails with a banner/SSH error,
    retries the connection tunneled through the native ssh.exe (ssh -W).
    """
    def _connect(sock_to_use):
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        kwargs = {
            "hostname": hostname,
            "port": port,
            "username": user,
            "timeout": SSH_CONNECT_TIMEOUT,
            "banner_timeout": 20,
            "auth_timeout": 20,
            "allow_agent": True,
            "look_for_keys": True,
        }
        if identity_file:
            kwargs["key_filename"] = identity_file
        if password:
            kwargs["password"] = password
            kwargs["look_for_keys"] = False
            kwargs["allow_agent"] = False
        if sock_to_use is not None:
            kwargs["sock"] = sock_to_use
        client.connect(**kwargs)
        return client

    if sock is not None:
        return _connect(sock)

    try:
        return _connect(None)
    except paramiko.AuthenticationException:
        # Auth failure means the transport itself works — retrying via
        # ssh.exe cannot help, and would mask the real (credential) error.
        raise
    except (paramiko.SSHException, EOFError, OSError) as original_error:
        # Windows corporate-VPN quirk: raw sockets get cut during the banner
        # exchange while native ssh.exe passes. Skip fallback when TCP itself
        # timed out, refused connection, or failed DNS resolution.
        unrecoverable_tcp = isinstance(
            original_error, (TimeoutError, socket.timeout, ConnectionRefusedError, socket.gaierror)
        )
        if os.name == "nt" and not unrecoverable_tcp:
            ssh_exe = _win_ssh_exe()
            if ssh_exe:
                pipe = None
                try:
                    pipe = _NativeSshPipe(ssh_exe, hostname, port, user, identity_file, password)
                    return _connect(pipe)
                except paramiko.AuthenticationException as fallback_error:
                    # The transport worked but credentials didn't — report
                    # that instead of the transport-level original error.
                    if pipe is not None:
                        pipe.close()
                    raise fallback_error
                except Exception:
                    # Fallback also failed at transport level — clean up the
                    # ssh.exe child so it doesn't linger as an orphan process.
                    if pipe is not None:
                        pipe.close()
        raise original_error


def _resolve_jump_info(host_info, hosts_by_alias):
    proxy_alias = host_info.get("proxy_jump")
    if not proxy_alias:
        return None
    return (hosts_by_alias or {}).get(proxy_alias) or {
        "alias": proxy_alias,
        "hostname": proxy_alias,
        "user": None,
        "port": 22,
        "identity_file": None,
        "password": None,
    }


def _pool_conn_key(host_info, hosts_by_alias=None):
    jump = _resolve_jump_info(host_info, hosts_by_alias)
    jump_sig = None
    if jump:
        jump_sig = (
            jump.get("hostname") or jump.get("alias"),
            jump.get("port", 22),
            jump.get("user"),
            jump.get("identity_file"),
            jump.get("password"),
        )
    return (
        host_info.get("alias"),
        host_info.get("hostname") or host_info.get("alias"),
        host_info.get("port", 22),
        host_info.get("user"),
        host_info.get("identity_file"),
        host_info.get("password"),
        host_info.get("proxy_command"),
        jump_sig,
    )


def _open_host_ssh_session(host_info, hosts_by_alias=None):
    """Open (client, jump_client) for host_info with keepalive enabled."""
    alias = host_info["alias"]
    hostname = host_info.get("hostname") or alias
    port = host_info.get("port", 22)
    user = host_info.get("user")
    jump_client = None
    sock = None
    try:
        jump_info = _resolve_jump_info(host_info, hosts_by_alias)
        proxy_cmd = host_info.get("proxy_command")
        if jump_info:
            jump_host = jump_info.get("hostname") or jump_info["alias"]
            jump_client = _make_ssh_client(
                jump_host,
                jump_info.get("port", 22),
                jump_info.get("user"),
                jump_info.get("identity_file"),
                jump_info.get("password"),
            )
            jt = jump_client.get_transport()
            if jt is not None:
                jt.set_keepalive(25)
                sock = jt.open_channel("direct-tcpip", (hostname, port), ("", 0))
        elif proxy_cmd:
            cmd = proxy_cmd.replace("%h", hostname).replace("%p", str(port))
            sock = paramiko.ProxyCommand(cmd)

        client = _make_ssh_client(
            hostname, port, user, host_info.get("identity_file"),
            host_info.get("password"), sock=sock,
        )
        tr = client.get_transport()
        if tr is not None:
            tr.set_keepalive(25)
        return client, jump_client
    except Exception:
        if jump_client is not None:
            try:
                jump_client.close()
            except Exception:
                pass
        raise


def _close_ssh_pair(client, jump_client):
    for c in (client, jump_client):
        if c is not None:
            try:
                c.close()
            except Exception:
                pass


def _is_ssh_pair_alive(client, jump_client):
    if client is None:
        return False
    tr = client.get_transport()
    if tr is None or not tr.is_active():
        return False
    if jump_client is not None:
        jt = jump_client.get_transport()
        if jt is None or not jt.is_active():
            return False
    return True


class SshConnectionPool:
    """Thread-safe persistent SSH connection pool with non-blocking prune & auto-reconnect."""

    def __init__(self):
        self._map_lock = threading.Lock()
        self._entries = {}  # alias -> dict(lock, key, client, jump_client, last_used, disposed)

    def _get_entry(self, alias):
        with self._map_lock:
            entry = self._entries.get(alias)
            if entry is None or entry.get("disposed"):
                entry = {
                    "lock": threading.Lock(),
                    "key": None,
                    "client": None,
                    "jump_client": None,
                    "last_used": 0.0,
                    "disposed": False,
                }
                self._entries[alias] = entry
            return entry

    def exec_command(self, host_info, command, hosts_by_alias=None, timeout=SSH_TIMEOUT, stdin_data=None, use_pool=True):
        """Execute remote shell command and return (exit_code, stdout_str, stderr_str)."""
        if not use_pool:
            client, jump_client = _open_host_ssh_session(host_info, hosts_by_alias)
            try:
                stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
                if stdin_data is not None:
                    stdin.write(stdin_data)
                    stdin.flush()
                    stdin.channel.shutdown_write()
                out = stdout.read().decode("utf-8", errors="replace")
                err = stderr.read().decode("utf-8", errors="replace")
                rc = stdout.channel.recv_exit_status()
                return rc, out, err
            finally:
                _close_ssh_pair(client, jump_client)

        alias = host_info["alias"]
        wanted_key = _pool_conn_key(host_info, hosts_by_alias)
        entry = self._get_entry(alias)

        with entry["lock"]:
            if entry["disposed"]:
                return self.exec_command(
                    host_info, command, hosts_by_alias=hosts_by_alias,
                    timeout=timeout, stdin_data=stdin_data, use_pool=use_pool,
                )
            try:
                reused = False
                if entry["key"] == wanted_key and _is_ssh_pair_alive(entry["client"], entry["jump_client"]):
                    reused = True
                else:
                    _close_ssh_pair(entry["client"], entry["jump_client"])
                    entry["client"], entry["jump_client"] = None, None
                    entry["key"] = wanted_key
                    entry["client"], entry["jump_client"] = _open_host_ssh_session(host_info, hosts_by_alias)

                try:
                    stdin, stdout, stderr = entry["client"].exec_command(command, timeout=timeout)
                    if stdin_data is not None:
                        stdin.write(stdin_data)
                        stdin.flush()
                        stdin.channel.shutdown_write()
                    out = stdout.read().decode("utf-8", errors="replace")
                    err = stderr.read().decode("utf-8", errors="replace")
                    rc = stdout.channel.recv_exit_status()
                    entry["last_used"] = time.time()
                    return rc, out, err
                except (paramiko.SSHException, EOFError, OSError):
                    _close_ssh_pair(entry["client"], entry["jump_client"])
                    entry["client"], entry["jump_client"] = None, None
                    if not reused or entry["disposed"]:
                        raise
                    # Cached connection dropped mid-flight: transparently reconnect once
                    entry["key"] = wanted_key
                    entry["client"], entry["jump_client"] = _open_host_ssh_session(host_info, hosts_by_alias)
                    stdin, stdout, stderr = entry["client"].exec_command(command, timeout=timeout)
                    if stdin_data is not None:
                        stdin.write(stdin_data)
                        stdin.flush()
                        stdin.channel.shutdown_write()
                    out = stdout.read().decode("utf-8", errors="replace")
                    err = stderr.read().decode("utf-8", errors="replace")
                    rc = stdout.channel.recv_exit_status()
                    entry["last_used"] = time.time()
                    return rc, out, err
            finally:
                if entry["disposed"]:
                    c, jc = entry["client"], entry["jump_client"]
                    entry["client"], entry["jump_client"] = None, None
                    _close_ssh_pair(c, jc)

    def prune(self, active_hosts, wait_close=False):
        """Detach and close pooled sessions for removed/changed hosts without blocking HTTP callers."""
        hosts_by_alias = {h["alias"]: h for h in active_hosts if h.get("alias")}
        valid_keys = {
            h["alias"]: _pool_conn_key(h, hosts_by_alias)
            for h in active_hosts
            if h.get("alias") and h.get("enabled", True)
        }
        to_close_pairs = []
        with self._map_lock:
            for alias, entry in list(self._entries.items()):
                if alias not in valid_keys or (entry["key"] is not None and entry["key"] != valid_keys[alias]):
                    self._entries.pop(alias, None)
                    entry["disposed"] = True
                    if entry["lock"].acquire(blocking=False):
                        try:
                            c, jc = entry["client"], entry["jump_client"]
                            entry["client"], entry["jump_client"] = None, None
                            if c is not None or jc is not None:
                                to_close_pairs.append((c, jc))
                        finally:
                            entry["lock"].release()

        if to_close_pairs:
            def _close_all():
                for c, jc in to_close_pairs:
                    _close_ssh_pair(c, jc)
            if wait_close:
                _close_all()
            else:
                threading.Thread(target=_close_all, daemon=True).start()


ssh_pool = SshConnectionPool()


def _build_unified_probe_cmd(metrics, disk_path=DEFAULT_DISK_PATH):
    """Combine system metrics and accelerator telemetry into a single remote bash execution."""
    want_sys = bool(metrics.get("cpu") or metrics.get("memory") or metrics.get("disk"))
    want_gpu = bool(metrics.get("gpu"))
    parts = []
    if want_sys:
        parts.append(f"export GNVITOP_DISK_PATH={shlex.quote(_normalize_disk_path(disk_path))}")
        parts.append(SYSTEM_CMD.strip())
    parts.append(f"echo '{_UNIFIED_SPLIT}'")
    if want_gpu:
        parts.append(COMBINED_CMD)
    inner = "\n".join(parts)
    return "bash -c " + shlex.quote(inner)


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


def _attach_processes(gpus, proc_output):
    """Parse process output (pid,gpu,mem,user[,etimes,full_cmd]) and attach to matching GPUs."""
    gpu_by_index = {g["index"]: g for g in gpus}
    for line in proc_output.split("\n"):
        if not line.strip():
            continue
        parts = line.split(",", 5)
        if len(parts) >= 4 and parts[0].strip().isdigit() and parts[1].strip().isdigit():
            user = parts[3].strip() if parts[3].strip() else "unknown"
            if user in SYSTEM_USERS:
                continue
            gpu_idx = int(parts[1].strip())
            elapsed_s, full_cmd = _parse_elapsed_and_cmd(parts[4:])
            proc = {
                "pid": int(parts[0].strip()),
                "gpu_memory_mb": float(parts[2].strip()) if parts[2].strip() else 0,
                "user": user,
                "elapsed_seconds": elapsed_s,
                "command": full_cmd,
            }
            if gpu_idx in gpu_by_index:
                gpu_by_index[gpu_idx]["processes"].append(proc)


def query_local_gpu(metrics=None, disk_path=DEFAULT_DISK_PATH):
    """Query the local machine for GPU information (single subprocess call)."""
    import socket

    metrics = _normalize_metrics(metrics)
    hostname = socket.gethostname()
    result = {
        "alias": "localhost",
        "hostname": hostname,
        "user": CURRENT_USER,
        "port": 0,
        "status": "error",
        "error": None,
        "gpus": [],
        "system": query_local_system(metrics, disk_path),
        "is_local": True,
    }

    if not metrics.get("gpu"):
        result["status"] = "ok"
        return result

    if os.name == "nt":
        # Windows has no POSIX shell for COMBINED_CMD — query nvidia-smi directly.
        _query_local_gpu_windows(result)
        return result

    try:
        output = subprocess.run(
            COMBINED_CMD, shell=True, capture_output=True, text=True, timeout=30
        ).stdout.strip()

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

    except FileNotFoundError:
        result["status"] = "no_gpu"
        result["error"] = "nvidia-smi not found"
    except subprocess.TimeoutExpired:
        result["error"] = "nvidia-smi timed out"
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


_gpu_stall_since = {}  # (alias, gpu_idx) -> epoch_ts when 0% util + >=1GB VRAM started
_gpu_stall_lock = threading.Lock()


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


def _is_tailscale_cgnat_ip(addr):
    """Return True if addr is an IPv4 in Tailscale's 100.64.0.0/10 range."""
    m = re.match(r"^100\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$", str(addr or "").strip())
    if not m:
        return False
    o2, o3, o4 = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return 64 <= o2 <= 127 and 0 <= o3 <= 255 and 0 <= o4 <= 255


def _resolve_effective_tailscale_ip(manual_ts, auto_ts, hostname=""):
    m = str(manual_ts or "").strip()
    if m:
        return m
    a = str(auto_ts or "").strip()
    if a:
        return a
    h = str(hostname or "").strip()
    if _is_tailscale_cgnat_ip(h):
        return h
    return ""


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


def _as_float(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _round_or_none(value, digits=1):
    value = _as_float(value)
    return round(value, digits) if value is not None else None


def _short_proc_label(command):
    """Extract a concise script/program name (<=36 chars) for compact time-series hover snapshots."""
    raw = str(command or "").strip()
    if not raw:
        return "proc"
    tokens = raw.split()
    exe = os.path.basename(tokens[0].replace("\\", "/"))
    # If launched via python / torchrun / bash / accelerate, try to find the main .py / module target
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


def discover_gadi_nodes(hosts_by_alias):
    """SSH to each gadi-like login node and discover allocated GPU compute nodes via qstat.

    Returns a list of host_info dicts for any active job nodes found.
    A host is treated as a Gadi login node if its HostName ends with '.nci.org.au'
    and it has no ProxyJump (i.e. it is itself the jump host).
    """
    discovered = []
    for alias, info in hosts_by_alias.items():
        hostname = info.get("hostname") or alias
        if not hostname.endswith(".nci.org.au"):
            continue
        if info.get("proxy_jump"):
            continue  # skip compute nodes, only query login nodes
        # SSH to login node and run qstat to find allocated nodes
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
            node_hostname = f"{node}.gadi.nci.org.au"
            discovered.append({
                "alias": node,
                "hostname": node_hostname,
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
    """Load enabled hosts (plus discovered Gadi nodes) for one query pass."""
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
    """Query all hosts concurrently, yielding each host result as it arrives.

    Single code path shared by the cached fetch and the SSE stream. When fully
    consumed, records history for the pass.
    """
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
    """Query all hosts (local + remote) concurrently and return sorted results."""
    return _sort_results(list(iter_gpu_results()))


def _tunnel_signature(host):
    """Connection-relevant fields of a host config; changes force a restart."""
    return (
        host.get("hostname") or host.get("alias"),
        host.get("port", 22),
        host.get("user"),
        host.get("tunnel_port") or DEFAULT_TUNNEL_PORT,
        host.get("identity_file"),
        bool(host.get("password")),
    )


def _bridge_channel(chan, target):
    """Bridge a reverse-forwarded SSH channel to a local TCP socket."""
    try:
        sock = socket.create_connection(target, timeout=15)
    except OSError:
        try:
            chan.close()
        except Exception:
            pass
        return

    def relay(src, dst):
        try:
            while True:
                data = src.recv(4096)
                if not data:
                    break
                dst.sendall(data)
        except Exception:
            pass
        finally:
            try:
                dst.shutdown(socket.SHUT_WR)
            except Exception:
                pass

    def wait_and_close():
        for t in threads:
            t.join()
        try:
            chan.close()
        except Exception:
            pass
        try:
            sock.close()
        except Exception:
            pass

    threads = [
        threading.Thread(target=relay, args=(chan, sock), daemon=True),
        threading.Thread(target=relay, args=(sock, chan), daemon=True),
    ]
    for t in threads:
        t.start()
    threading.Thread(target=wait_and_close, daemon=True).start()


class TunnelManager:
    """Maintains persistent reverse SSH tunnels (server:port -> local:port).

    Equivalent to `ssh -R <port>:127.0.0.1:<port>` per host: the server
    listens on the port and traffic is forwarded to the same port on the
    machine running gnvitop (e.g. a local proxy on 7890).
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._tunnels = {}  # alias -> state dict

    def sync(self, hosts):
        """Start tunnels for enabled hosts with tunnel_enabled; stop the rest."""
        wanted = {}
        for h in hosts:
            if h.get("enabled", True) and h.get("tunnel_enabled"):
                wanted[h["alias"]] = h
        with self._lock:
            for alias, state in list(self._tunnels.items()):
                host = wanted.get(alias)
                if host is None or state["signature"] != _tunnel_signature(host):
                    self._stop_locked(alias)
            for alias, host in wanted.items():
                if alias not in self._tunnels:
                    state = {
                        "host": dict(host),
                        "signature": _tunnel_signature(host),
                        "stop": threading.Event(),
                        "client": None,
                        "thread": None,
                        "status": "starting",
                        "error": None,
                    }
                    state["thread"] = threading.Thread(
                        target=self._run, args=(state,), daemon=True)
                    self._tunnels[alias] = state
                    state["thread"].start()

    def _stop_locked(self, alias):
        state = self._tunnels.pop(alias)
        state["stop"].set()
        client = state.get("client")
        if client is not None:
            threading.Thread(target=_close_ssh_pair, args=(client, None), daemon=True).start()

    def _run(self, state):
        backoff = 5
        while not state["stop"].is_set():
            host = state["host"]
            port = host.get("tunnel_port") or DEFAULT_TUNNEL_PORT
            client = None
            try:
                client = _make_ssh_client(
                    host.get("hostname") or host.get("alias"),
                    host.get("port", 22),
                    host.get("user"),
                    host.get("identity_file"),
                    host.get("password"),
                )
                state["client"] = client
                transport = client.get_transport()
                transport.set_keepalive(30)
                transport.request_port_forward("127.0.0.1", port)
                state["status"] = "running"
                state["error"] = None
                while not state["stop"].is_set() and transport.is_active():
                    chan = transport.accept(1.0)
                    if chan is None:
                        continue
                    threading.Thread(
                        target=_bridge_channel,
                        args=(chan, ("127.0.0.1", port)),
                        daemon=True,
                    ).start()
                if not state["stop"].is_set():
                    state["status"] = "reconnecting"
                    state["error"] = "连接断开"
            except Exception as e:
                state["status"] = "reconnecting"
                state["error"] = f"{type(e).__name__}: {e}"
                if "forwarding request denied" in str(e):
                    state["error"] += f"（端口 {port} 可能已被占用，例如手动开启的 SSH 会话）"
            finally:
                state["client"] = None
                if client is not None:
                    try:
                        transport = client.get_transport()
                        if transport is not None:
                            transport.cancel_port_forward("127.0.0.1", port)
                    except Exception:
                        pass
                    try:
                        client.close()
                    except Exception:
                        pass
            if state["stop"].wait(backoff):
                break
            backoff = min(backoff * 2, 60)
        state["status"] = "stopped"

    def statuses(self):
        with self._lock:
            return {
                alias: {
                    "status": st["status"],
                    "port": st["host"].get("tunnel_port") or DEFAULT_TUNNEL_PORT,
                    "error": st["error"],
                }
                for alias, st in self._tunnels.items()
            }


tunnel_manager = TunnelManager()


def _host_probe_signature(host):
    """Fields that require re-probing a remote host over SSH."""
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
    """Connection-target fields (changes reset card to 'connecting' placeholder)."""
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


def _probe_selected_hosts_async(version, probe_local, dirty_hosts, hosts_by_alias, metrics, local_disk_path, local_agent, hang_minutes=20.0):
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

        # Preserve already-discovered Gadi compute nodes if any login node remains enabled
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
    """Run fetch_all_gpu_info and update cache; discard stale-version full passes."""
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
    """Spawn a background refresh thread if one isn't already running."""
    global _bg_refresh_running
    with _bg_refresh_lock:
        if _bg_refresh_running:
            return
        _bg_refresh_running = True
    t = threading.Thread(target=_do_background_refresh, daemon=True)
    t.start()


def _start_background_warmer():
    """Background thread that keeps cache warm by refreshing every CACHE_TTL seconds."""
    def _prepare_history():
        try:
            _get_history_store().prepare()
        except Exception:
            app.logger.exception("Could not prepare history storage")

    threading.Thread(target=_prepare_history, daemon=True).start()

    def _warmer():
        # Initial warm-up: start immediately so first page load hits cached data
        _do_background_refresh()
        while True:
            time.sleep(CACHE_TTL)
            _do_background_refresh()

    t = threading.Thread(target=_warmer, daemon=True)
    t.start()


@app.route("/")
def index():
    import socket
    host_info = f"{getpass.getuser()}@{socket.gethostname()}"
    html = DASHBOARD_HTML.replace("{{GNVITOP_HOST_INFO}}", host_info).replace("{{GNVITOP_VERSION}}", __version__)
    return Response(html, mimetype="text/html")


@app.route("/api/gpus")
def api_gpus():
    """Return cached data immediately; trigger background refresh if cache is stale."""
    now = time.time()
    with cache_lock:
        data = cache["data"]
        last_update = cache["last_update"]

    if now - last_update > CACHE_TTL:
        _trigger_background_refresh()

    return jsonify({"hosts": data, "updated_at": last_update})


@app.route("/healthz")
def healthz():
    return jsonify({"ok": True, "version": __version__})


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
        "config_path": SERVER_CONFIG_PATH,
        "ssh_config_path": SSH_CONFIG_PATH,
        "cached_hosts": cached_hosts,
        "updated_at": updated_at,
    }


def _maybe_auto_export_prompt(saved_payload):
    """Write CLUSTER_PROMPT.md automatically if auto_export_enabled is True."""
    agent_cfg = (saved_payload or {}).get("agent_config") or {}
    if not agent_cfg.get("auto_export_enabled", True):
        return None
    export_path = agent_cfg.get("auto_export_path")
    if not export_path:
        return None
    try:
        from .prompt_builder import write_agent_prompt_file
        with cache_lock:
            live_hosts = list(cache["data"])
        return write_agent_prompt_file(saved_payload, live_hosts=live_hosts)
    except ImportError:
        return None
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

    saved = save_server_config(
        normalized,
        monitor_local,
        metrics,
        local_disk_path,
        zones=zones,
        agent_config=agent_config,
        webhook_config=webhook_config,
        open_browser=open_browser,
    )
    _reconcile_cache_after_config_change(prev_payload, saved)
    tunnel_manager.sync(saved["hosts"])
    exported_path = _maybe_auto_export_prompt(saved)
    resp = _public_config_response(saved)
    if exported_path:
        resp["exported_prompt_path"] = exported_path
    return jsonify(resp)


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
    """Test SSH connectivity and GPU detection for a single (possibly unsaved) host."""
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
    # A test always probes GPUs, even if the host's GPU metric is disabled.
    normalized["metrics"] = {**_normalize_metrics(normalized.get("metrics")), "gpu": True}
    hosts_by_alias = {h["alias"]: h for h in load_server_config()}
    return jsonify(query_gpu(normalized, hosts_by_alias, use_pool=False))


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


@app.route("/api/refresh")
def api_refresh():
    """Force a synchronous refresh and return fresh data without holding cache_lock during SSH."""
    with cache_lock:
        start_version = _config_version
    fresh = fetch_all_gpu_info()
    with cache_lock:
        if _config_version == start_version:
            cache["data"] = fresh
            cache["last_update"] = time.time()
        return jsonify({"hosts": cache["data"], "updated_at": cache["last_update"]})


@app.route("/api/refresh/<path:alias>", methods=["POST"])
def api_refresh_single_host(alias):
    """Probe a single configured host immediately and patch cache['data']."""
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
    """SSE endpoint: streams each host result as it arrives, then a 'done' event."""
    def generate():
        with cache_lock:
            start_version = _config_version
        results = []
        for host_result in iter_gpu_results():
            results.append(host_result)
            yield f"data: {json.dumps({'host': host_result})}\n\n"

        # Update cache with fresh streamed data if config hasn't changed mid-stream
        sorted_results = _sort_results(results)
        updated_at = time.time()
        with cache_lock:
            if _config_version == start_version:
                cache["data"] = sorted_results
                cache["last_update"] = updated_at
            else:
                updated_at = cache["last_update"]

        yield f"data: {json.dumps({'done': True, 'updated_at': updated_at})}\n\n"

    return Response(generate(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ── Agent Prompt & Webhook Notification Endpoints ─────────────────────────────
from .notifier import notification_monitor, send_notification
from .prompt_builder import build_agent_prompt, write_agent_prompt_file

register_refresh_callback(notification_monitor.evaluate)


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
    status_code = 200 if ok else 400
    return jsonify({"ok": ok, "detail": detail}), status_code


@app.route("/api/notify/send", methods=["POST"])
def api_notify_send():
    body = request.get_json(silent=True) or {}
    cfg = load_config_payload()
    wh = cfg.get("webhook_config") or {}
    title = str(body.get("title") or "gnvitop Agent 通知").strip()
    message = str(body.get("message") or "").strip()
    if not message:
        return jsonify({"ok": False, "error": "message is required"}), 400
    ok, detail = send_notification(
        wh,
        title=title,
        message=message,
        event_type=str(body.get("event") or "agent"),
        host=str(body.get("host") or socket.gethostname()),
        priority=body.get("priority"),
        tags=body.get("tags"),
    )
    return jsonify({"ok": ok, "detail": detail}), (200 if ok else 400)


# ── SSH Passwordless Mesh Matrix & One-Click Provisioning Endpoints ───────────
from .ssh_mesh import probe_ssh_mesh, provision_ssh_trust


def _inject_live_tailscale_ips(cfg):
    """Enrich config payload copy with live auto-detected tailscale_ip from cache when unset."""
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
