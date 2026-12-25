"""Configuration normalization, credential encryption, and persistence for gnvitop."""

import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import threading
import time

from .prompt_builder import normalize_prompt_options

PASSWORD_ENC_PREFIX = "gnv1:"
DEFAULT_DISK_PATH = "~"
DEFAULT_TUNNEL_PORT = 7890
DEFAULT_PROMPT_EXPORT_PATH = os.path.expanduser("~/.gnvitop/CLUSTER_PROMPT.md")
DEFAULT_TRANSFER_NOTE = (
    "同网段机器之间优先使用局域网内网 IP 通过 rsync 高速传输；"
    "跨 Tailscale 网段或临时租用服务器严禁直接跨网段传大权重/大数据集，"
    "统一通过 ModelScope 仓库中转，SSH/Tailscale 仅传输代码、日志与轻量评估结果。"
)
DEFAULT_METRICS = {
    "gpu": True,
    "cpu": True,
    "memory": True,
    "disk": True,
}
_VALID_EGRESS_MODES = frozenset({"direct", "zone_proxy", "peer_proxy", "tunnel", "custom_proxy"})

config_io_lock = threading.RLock()


def parse_ssh_config(path):
    """Parse ~/.ssh/config and return a list of hosts."""
    hosts = []
    current = None

    if not path or not os.path.exists(path):
        return hosts

    with open(path, "r", encoding="utf-8", errors="replace") as f:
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
                lk = key.lower()
                if lk == "hostname":
                    current["hostname"] = value
                elif lk == "user":
                    current["user"] = value
                elif lk == "port":
                    try:
                        current["port"] = int(value)
                    except ValueError:
                        current["port"] = 22
                elif lk == "identityfile":
                    current["identity_file"] = os.path.expanduser(value)
                elif lk == "proxyjump":
                    current["proxy_jump"] = value.split(",")[0].strip()
                elif lk == "proxycommand":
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


def _normalize_metrics(metrics):
    source = metrics if isinstance(metrics, dict) else {}
    return {key: bool(source.get(key, default)) for key, default in DEFAULT_METRICS.items()}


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


def _normalize_agent_config(cfg, default_prompt_export_path=DEFAULT_PROMPT_EXPORT_PATH):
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
    auto_path = os.path.expanduser(auto_path) if auto_path else default_prompt_export_path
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


def _normalize_ui_prefs(cfg):
    """Normalize cross-device dashboard UI preferences (order, collapsed cards, watched bells)."""
    src = cfg if isinstance(cfg, dict) else {}

    def _clean_str_list(val):
        if not isinstance(val, list):
            return []
        seen = set()
        out = []
        for item in val:
            s = str(item or "").strip()
            if s and s not in seen:
                seen.add(s)
                out.append(s)
        return out

    try:
        updated_at = max(0.0, float(src.get("updated_at") or 0.0))
    except (TypeError, ValueError):
        updated_at = 0.0

    return {
        "host_order": _clean_str_list(src.get("host_order")),
        "collapsed_hosts": _clean_str_list(src.get("collapsed_hosts")),
        "watched_hosts": _clean_str_list(src.get("watched_hosts")),
        "updated_at": round(updated_at, 3),
    }


def public_webhook_config(cfg):
    """Expose webhook config to UI without raw secrets."""
    data = dict(_normalize_webhook_config(cfg))
    data["has_ntfy_password"] = bool(data.get("ntfy_password"))
    data["has_ntfy_token"] = bool(data.get("ntfy_token"))
    data.pop("ntfy_password", None)
    data.pop("ntfy_token", None)
    return data


def public_host_config(host):
    """Expose host config to UI without raw password."""
    data = dict(_normalize_host_config(host))
    data["has_password"] = bool(data.get("password"))
    data.pop("password", None)
    return data


def _host_endpoint_key(host):
    normalized = _normalize_host_config(host)
    hostname = (normalized.get("hostname") or normalized.get("alias") or "").lower()
    return f"{hostname}:{normalized.get('port', 22)}"


def load_secret_key(secret_key_path):
    """Load (or create) the local key file used to encrypt stored passwords."""
    try:
        with open(secret_key_path, "rb") as f:
            key = f.read()
        if len(key) >= 32:
            return key
    except OSError:
        pass
    key = os.urandom(32)
    parent = os.path.dirname(os.path.abspath(secret_key_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(secret_key_path, "wb") as f:
        f.write(key)
    try:
        os.chmod(secret_key_path, 0o600)
    except OSError:
        pass
    return key


def encrypt_password(plain, secret_key_path, prefix=PASSWORD_ENC_PREFIX):
    """Encrypt a password for at-rest storage (stdlib-only, local key file)."""
    if not plain or plain.startswith(prefix):
        return plain
    key = load_secret_key(secret_key_path)
    data = plain.encode("utf-8")
    nonce = os.urandom(16)
    stream = hashlib.pbkdf2_hmac("sha256", key, nonce, 1000, dklen=len(data))
    ciphertext = bytes(a ^ b for a, b in zip(data, stream))
    tag = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
    return (
        prefix
        + base64.urlsafe_b64encode(nonce).decode() + ":"
        + base64.urlsafe_b64encode(ciphertext).decode() + ":"
        + base64.urlsafe_b64encode(tag).decode()
    )


def decrypt_password(token, secret_key_path, prefix=PASSWORD_ENC_PREFIX):
    """Decrypt a stored password token; returns None if it cannot be recovered."""
    if not token or not token.startswith(prefix):
        return token or None
    try:
        _, nonce_b64, ciphertext_b64, tag_b64 = token.split(":")
        nonce = base64.urlsafe_b64decode(nonce_b64)
        ciphertext = base64.urlsafe_b64decode(ciphertext_b64)
        tag = base64.urlsafe_b64decode(tag_b64)
    except (ValueError, binascii.Error):
        return None
    key = load_secret_key(secret_key_path)
    expected = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(expected, tag):
        return None
    stream = hashlib.pbkdf2_hmac("sha256", key, nonce, 1000, dklen=len(ciphertext))
    return bytes(a ^ b for a, b in zip(ciphertext, stream)).decode("utf-8", errors="replace")


def read_raw_config_file(server_config_path):
    if not server_config_path or not os.path.exists(server_config_path):
        return {}
    try:
        with open(server_config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def build_config_payload(
    hosts,
    monitor_local=True,
    metrics=None,
    local_disk_path=DEFAULT_DISK_PATH,
    zones=None,
    agent_config=None,
    webhook_config=None,
    open_browser=True,
    ui_prefs=None,
    ssh_config_path="",
):
    normalized_metrics = _normalize_metrics(metrics)
    return {
        "version": 2,
        "imported_from_ssh": True,
        "ssh_config_path": ssh_config_path,
        "monitor_local": bool(monitor_local),
        "open_browser": bool(open_browser),
        "metrics": normalized_metrics,
        "local_disk_path": _normalize_disk_path(local_disk_path),
        "hosts": _dedupe_hosts(hosts, default_metrics=normalized_metrics),
        "zones": _normalize_zones(zones or []),
        "agent_config": _normalize_agent_config(agent_config),
        "webhook_config": _normalize_webhook_config(webhook_config),
        "ui_prefs": _normalize_ui_prefs(ui_prefs),
    }


def _persist_encrypted_payload(payload, server_config_path, secret_key_path, prefix=PASSWORD_ENC_PREFIX):
    disk_payload = json.loads(json.dumps(payload))
    for host in disk_payload["hosts"]:
        host["password"] = encrypt_password(host.get("password"), secret_key_path, prefix=prefix)
    wh_disk = disk_payload.get("webhook_config") or {}
    if wh_disk.get("ntfy_password"):
        wh_disk["ntfy_password"] = encrypt_password(wh_disk["ntfy_password"], secret_key_path, prefix=prefix)
    if wh_disk.get("ntfy_token"):
        wh_disk["ntfy_token"] = encrypt_password(wh_disk["ntfy_token"], secret_key_path, prefix=prefix)

    parent = os.path.dirname(os.path.abspath(server_config_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(server_config_path, "w", encoding="utf-8") as f:
        json.dump(disk_payload, f, indent=2, ensure_ascii=False)


def write_server_config(
    hosts,
    monitor_local=True,
    metrics=None,
    local_disk_path=DEFAULT_DISK_PATH,
    zones=None,
    agent_config=None,
    webhook_config=None,
    open_browser=None,
    ui_prefs=None,
    *,
    server_config_path,
    secret_key_path,
    ssh_config_path,
    prefix=PASSWORD_ENC_PREFIX,
):
    with config_io_lock:
        if zones is None or agent_config is None or webhook_config is None or open_browser is None or ui_prefs is None:
            existing_raw = read_raw_config_file(server_config_path)
            if zones is None:
                zones = existing_raw.get("zones", [])
            if agent_config is None:
                agent_config = existing_raw.get("agent_config")
            if open_browser is None:
                open_browser = existing_raw.get("open_browser", True)
            if ui_prefs is None:
                ui_prefs = existing_raw.get("ui_prefs")
            if webhook_config is None:
                raw_wh = existing_raw.get("webhook_config") or {}
                if isinstance(raw_wh, dict):
                    raw_wh = dict(raw_wh)
                    if raw_wh.get("ntfy_password"):
                        raw_wh["ntfy_password"] = decrypt_password(raw_wh["ntfy_password"], secret_key_path, prefix=prefix)
                    if raw_wh.get("ntfy_token"):
                        raw_wh["ntfy_token"] = decrypt_password(raw_wh["ntfy_token"], secret_key_path, prefix=prefix)
                webhook_config = raw_wh

        payload = build_config_payload(
            hosts,
            monitor_local,
            metrics,
            local_disk_path,
            zones=zones,
            agent_config=agent_config,
            webhook_config=webhook_config,
            open_browser=open_browser,
            ui_prefs=ui_prefs,
            ssh_config_path=ssh_config_path,
        )
        _persist_encrypted_payload(payload, server_config_path, secret_key_path, prefix=prefix)
        return payload


def read_config_payload(*, server_config_path, secret_key_path, ssh_config_path, prefix=PASSWORD_ENC_PREFIX):
    """Load full managed config payload, importing ~/.ssh/config on first run."""
    with config_io_lock:
        if not os.path.exists(server_config_path):
            hosts = parse_ssh_config(ssh_config_path)
            payload = build_config_payload(
                hosts,
                monitor_local=True,
                metrics=DEFAULT_METRICS,
                local_disk_path=DEFAULT_DISK_PATH,
                ssh_config_path=ssh_config_path,
            )
            _persist_encrypted_payload(payload, server_config_path, secret_key_path, prefix=prefix)
            return payload

        data = read_raw_config_file(server_config_path)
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
                host["password"] = decrypt_password(host["password"], secret_key_path, prefix=prefix)

        raw_wh = data.get("webhook_config") if isinstance(data.get("webhook_config"), dict) else {}
        wh = _normalize_webhook_config(raw_wh)
        if wh.get("ntfy_password"):
            wh["ntfy_password"] = decrypt_password(wh["ntfy_password"], secret_key_path, prefix=prefix)
        if wh.get("ntfy_token"):
            wh["ntfy_token"] = decrypt_password(wh["ntfy_token"], secret_key_path, prefix=prefix)

        ui_prefs = _normalize_ui_prefs(data.get("ui_prefs"))
        # Backward compatibility: if ui_prefs.watched_hosts is empty and updated_at == 0,
        # seed watched_hosts from webhook_config.events.watched_hosts if present.
        if ui_prefs["updated_at"] == 0 and not ui_prefs["watched_hosts"] and wh["events"].get("watched_hosts"):
            ui_prefs["watched_hosts"] = list(wh["events"]["watched_hosts"])

        return {
            "version": data.get("version", 2),
            "imported_from_ssh": data.get("imported_from_ssh", True),
            "ssh_config_path": data.get("ssh_config_path", ssh_config_path),
            "monitor_local": bool(data.get("monitor_local", True)),
            "open_browser": bool(data.get("open_browser", True)),
            "metrics": metrics,
            "local_disk_path": _normalize_disk_path(local_disk_path),
            "hosts": hosts,
            "zones": _normalize_zones(data.get("zones", [])),
            "agent_config": _normalize_agent_config(data.get("agent_config")),
            "webhook_config": wh,
            "ui_prefs": ui_prefs,
        }


def update_ui_prefs(
    prefs_patch,
    *,
    server_config_path,
    secret_key_path,
    ssh_config_path,
    prefix=PASSWORD_ENC_PREFIX,
    now_ts=None,
):
    """Atomically merge partial cross-device UI prefs and persist to disk."""
    patch_dict = prefs_patch if isinstance(prefs_patch, dict) else {}
    with config_io_lock:
        current = read_config_payload(
            server_config_path=server_config_path,
            secret_key_path=secret_key_path,
            ssh_config_path=ssh_config_path,
            prefix=prefix,
        )
        merged_ui = dict(current.get("ui_prefs") or {})
        for key in ("host_order", "collapsed_hosts", "watched_hosts"):
            if key in patch_dict and isinstance(patch_dict[key], list):
                merged_ui[key] = patch_dict[key]
        merged_ui["updated_at"] = round(time.time() if now_ts is None else float(now_ts), 3)
        normalized_ui = _normalize_ui_prefs(merged_ui)

        wh = dict(current.get("webhook_config") or {})
        if "watched_hosts" in patch_dict and isinstance(wh.get("events"), dict):
            wh["events"] = dict(wh["events"], watched_hosts=list(normalized_ui["watched_hosts"]))

        saved = write_server_config(
            current["hosts"],
            current["monitor_local"],
            current["metrics"],
            current["local_disk_path"],
            zones=current["zones"],
            agent_config=current["agent_config"],
            webhook_config=wh,
            open_browser=current.get("open_browser", True),
            ui_prefs=normalized_ui,
            server_config_path=server_config_path,
            secret_key_path=secret_key_path,
            ssh_config_path=ssh_config_path,
            prefix=prefix,
        )
        return saved["ui_prefs"]
