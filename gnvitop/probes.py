"""Remote shell commands, accelerator output parsers, and local system/GPU probes."""

import getpass
import json
import math
import os
import re
import shlex
import socket
import subprocess
import time

from .config import DEFAULT_DISK_PATH, _normalize_disk_path, _normalize_metrics

_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0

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

SYSTEM_USERS = frozenset({
    "root", "gdm", "lightdm", "sddm", "nvidia-persistenced",
    "Xorg", "gnome-shell",
})

_TPU_HBM_MB_PER_CHIP = {
    "v4": 32 * 1024,
    "v5e": 16 * 1024,
    "v6e": 32 * 1024,
}
_TPU_DEFAULT_HBM_MB = 32 * 1024


def _as_float(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _round_or_none(value, digits=1):
    value = _as_float(value)
    return round(value, digits) if value is not None else None


def _nonneg_float(value, digits=1):
    num = _as_float(value)
    if num is None or num < 0:
        return None
    return round(num, digits)


def _parse_combined_output(output):
    """Split combined command output into (gpu_part, proc_part, vendor)."""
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
    """Parse default mx-smi table output into GPU dicts."""
    gpus = []
    lines = output.split("\n")
    row1_re = re.compile(
        r"\|\s*(\d+)\s+([\w ]+?)\s+(?:Off|On)\s*\|[^|]+\|\s*(\d+)%"
    )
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


def _build_tpu_gpus(chip_count_output):
    """Build GPU-like dicts for each TPU chip."""
    try:
        num_chips = int(chip_count_output.strip().split()[0])
    except (ValueError, IndexError):
        num_chips = 4
    hbm_mb = _TPU_DEFAULT_HBM_MB
    return [
        {
            "index": i,
            "name": "Google TPU v4",
            "memory_total_mb": hbm_mb,
            "memory_used_mb": -1,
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
    """Attach running Python processes to chip 0."""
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


def query_local_gpu(metrics=None, disk_path=DEFAULT_DISK_PATH):
    """Query the local machine for GPU information (single subprocess call)."""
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
