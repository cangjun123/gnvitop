"""Customizable Markdown prompt builder for Agent cluster scheduling."""

from datetime import datetime, timezone
import os
import re


NO_PROXY_DEFAULT = "localhost,127.0.0.1,192.168.0.0/16,10.0.0.0/8,172.16.0.0/12,100.64.0.0/10"

_CONNECTIVITY_LABELS = {
    "lan": "与主控同局域网直连（高速内网互通，可直接 rsync 传输文件）",
    "tailscale": "跨网段 Tailscale 互联（带宽有限，仅用于控制与轻量文件；大文件请走中转仓库）",
    "public": "公网 / 外部 SSH 连接（注意带宽与租期限制）",
}

# ── Built-in Editable Templates & Style Presets ──────────────────────────────

DEFAULT_DOC_TEMPLATE = """# 算力集群说明（{{preset_name}}）
> 导出时间：{{export_time}} | 主控节点：{{master_info}}

{{task_note_section}}
{{rules_section}}
{{topology_section}}
## 可用服务器清单（共 {{host_count}} 台）

{{hosts_section}}"""

DEFAULT_RULES_TEXT = """## 1. 使用说明
- 下方列出的是当前任务允许使用的服务器与显卡范围；分配任务前请先确认目标显卡实时空闲（无他人进程占用）。
- 请仅在允许的显卡范围内使用机器，勿触碰未授权显卡。
{{notify_line}}"""

STRICT_RULES_TEXT = """## 1. 核心操作铁律（必须严格遵守）
1. **动静双重选卡确认**：下方列出的是允许使用的卡号上限。每次派发新任务前，请先执行 `gnvitop --agent`（或 `ssh <别名> nvidia-smi`）确认目标卡当前显存占用 < 10% 且无其他用户进程。
2. **强制硬件隔离**：启动任务必须显式指定 `CUDA_VISIBLE_DEVICES=<选定的允许卡号>`（沐曦卡用 `MACA_VISIBLE_DEVICES`），严禁不设变量直接启动。
3. **后台守护防断连**：远程训练请使用 `tmux` 或 `nohup` 在后台运行并落盘日志，避免连接中断导致任务退出。
4. **维护本地任务台账**：在本地记录已分配的机器、卡号与任务状态，避免并发派单撞车。
{{notify_line}}"""

DEFAULT_HOST_TEMPLATE = """### [{{alias}}]（{{zone_and_type}} | {{gpu_spec}}）
{{ssh_line}}
{{ephemeral_line}}
{{gpus_line}}
{{env_line}}
{{disk_line}}
{{proxy_line}}
{{note_line}}
{{cmd_block}}"""

MINIMAL_HOST_TEMPLATE = """### {{alias}}（{{zone_and_type}} | {{gpu_spec}}）
{{ssh_line}}
{{gpus_line}}
{{ephemeral_line}}
{{proxy_line}}
{{note_line}}"""

DEFAULT_CMD_TEMPLATE = """```bash
{{proxy_export_line}}
{{workdir_cd_line}}
{{device_env_prefix}}nohup {{python_or_default}} <train_script.py> > train.log 2>&1 &
```"""

PROMPT_STYLE_PRESETS = {
    "standard": {
        "label": "标准清爽（无具体启动命令）",
        "show_rules": True,
        "show_topology": True,
        "show_ssh": True,
        "show_ephemeral": True,
        "show_gpus": True,
        "show_forbidden_gpus": True,
        "show_env": True,
        "show_disk": True,
        "show_proxy": True,
        "proxy_only_when_needed": False,
        "show_note": True,
        "show_cmd_template": False,
        "doc_template": DEFAULT_DOC_TEMPLATE,
        "rules_text": DEFAULT_RULES_TEXT,
        "host_template": DEFAULT_HOST_TEMPLATE,
        "cmd_template": DEFAULT_CMD_TEMPLATE,
    },
    "minimal": {
        "label": "极简清单（仅机器关系与可用卡）",
        "show_rules": False,
        "show_topology": True,
        "show_ssh": True,
        "show_ephemeral": True,
        "show_gpus": True,
        "show_forbidden_gpus": False,
        "show_env": False,
        "show_disk": False,
        "show_proxy": True,
        "proxy_only_when_needed": True,
        "show_note": True,
        "show_cmd_template": False,
        "doc_template": DEFAULT_DOC_TEMPLATE,
        "rules_text": "",
        "host_template": MINIMAL_HOST_TEMPLATE,
        "cmd_template": DEFAULT_CMD_TEMPLATE,
    },
    "strict": {
        "label": "严格指令（含铁律与 bash 启动模板）",
        "show_rules": True,
        "show_topology": True,
        "show_ssh": True,
        "show_ephemeral": True,
        "show_gpus": True,
        "show_forbidden_gpus": True,
        "show_env": True,
        "show_disk": True,
        "show_proxy": True,
        "proxy_only_when_needed": False,
        "show_note": True,
        "show_cmd_template": True,
        "doc_template": DEFAULT_DOC_TEMPLATE,
        "rules_text": STRICT_RULES_TEXT,
        "host_template": DEFAULT_HOST_TEMPLATE,
        "cmd_template": DEFAULT_CMD_TEMPLATE,
    },
}


def normalize_prompt_options(raw):
    """Return normalized prompt template & field toggle options."""
    src = raw if isinstance(raw, dict) else {}
    style = str(src.get("style") or "standard").strip()
    if style not in ("standard", "minimal", "strict", "custom"):
        style = "standard"
    base = PROMPT_STYLE_PRESETS.get(style, PROMPT_STYLE_PRESETS["standard"])
    return {
        "style": style,
        "show_rules": bool(src.get("show_rules", base["show_rules"])),
        "show_topology": bool(src.get("show_topology", base["show_topology"])),
        "show_ssh": bool(src.get("show_ssh", base["show_ssh"])),
        "show_ephemeral": bool(src.get("show_ephemeral", base["show_ephemeral"])),
        "show_gpus": bool(src.get("show_gpus", base["show_gpus"])),
        "show_forbidden_gpus": bool(src.get("show_forbidden_gpus", base["show_forbidden_gpus"])),
        "show_env": bool(src.get("show_env", base["show_env"])),
        "show_disk": bool(src.get("show_disk", base["show_disk"])),
        "show_proxy": bool(src.get("show_proxy", base["show_proxy"])),
        "proxy_only_when_needed": bool(src.get("proxy_only_when_needed", base["proxy_only_when_needed"])),
        "show_note": bool(src.get("show_note", base["show_note"])),
        "show_cmd_template": bool(src.get("show_cmd_template", base["show_cmd_template"])),
        "doc_template": str(src["doc_template"]) if "doc_template" in src and src["doc_template"] is not None else base["doc_template"],
        "rules_text": str(src["rules_text"]) if "rules_text" in src and src["rules_text"] is not None else base["rules_text"],
        "host_template": str(src["host_template"]) if "host_template" in src and src["host_template"] is not None else base["host_template"],
        "cmd_template": str(src["cmd_template"]) if "cmd_template" in src and src["cmd_template"] is not None else base["cmd_template"],
    }


def _render_template(template_str, variables, collapse_empty_lines=True):
    """Replace {{var}} placeholders and cleanly remove lines left empty by suppressed variables."""
    lines_out = []
    for raw_line in str(template_str or "").splitlines():
        has_placeholder = "{{" in raw_line and "}}" in raw_line

        def _repl(match):
            key = match.group(1).strip()
            val = variables.get(key, "")
            return "" if val is None else str(val)

        rendered = re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", _repl, raw_line)
        # If a line consisted purely of placeholders/whitespace that evaluated to empty, drop the line completely!
        if has_placeholder and not rendered.strip():
            continue
        lines_out.append(rendered)

    text = "\n".join(lines_out)
    if collapse_empty_lines:
        text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_iso_datetime(value):
    """Parse flexible ISO-8601 / datetime-local string into epoch seconds, or None."""
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M"):
            try:
                dt = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        else:
            return None
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt.timestamp()


def format_expiry_status(expires_at, now_ts=None):
    """Return (status_tag, remaining_hours) for an expires_at string."""
    exp_ts = parse_iso_datetime(expires_at)
    if exp_ts is None:
        return (f"到期时间：{expires_at}" if expires_at else "", None)
    now = datetime.now(timezone.utc).timestamp() if now_ts is None else now_ts
    rem_hours = (exp_ts - now) / 3600.0
    dt_str = datetime.fromtimestamp(exp_ts).strftime("%Y-%m-%d %H:%M")
    if rem_hours <= 0:
        return (f"⛔ 已于 {dt_str} 到期", rem_hours)
    if rem_hours < 1:
        mins = max(1, int(rem_hours * 60))
        return (f"⏰ 即将到期：{dt_str}（仅剩 {mins} 分钟）", rem_hours)
    return (f"⏰ 到期时间：{dt_str}（剩余约 {rem_hours:.1f} 小时）", rem_hours)


def resolve_host_proxy_url(host, zones_by_name, hosts_by_alias):
    """Resolve concrete HTTP(S)_PROXY URL and human explanation for a host."""
    mode = host.get("egress_mode") or ("tunnel" if host.get("tunnel_enabled") else "direct")
    if mode == "direct":
        return None, "外网直连（不限速）"

    if mode == "tunnel":
        port = host.get("tunnel_port") or 7890
        return f"http://127.0.0.1:{port}", f"SSH 反向隧道代理（127.0.0.1:{port}）"

    if mode == "custom_proxy":
        url = (host.get("egress_proxy_url") or "").strip()
        if url and "://" not in url:
            url = "http://" + url
        return (url or None), (f"自定义代理 `{url}`" if url else "未填写自定义代理地址")

    if mode == "peer_proxy":
        peer_alias = (host.get("egress_peer") or "").strip()
        port = host.get("egress_port") or 7890
        peer = hosts_by_alias.get(peer_alias)
        if peer:
            peer_ip = (peer.get("lan_ip") or peer.get("hostname") or peer_alias).strip()
            url = f"http://{peer_ip}:{port}"
            return url, f"借道同网段主机 `{peer_alias}`（代理 `{url}`）绕过外网限速"
        if peer_alias:
            url = f"http://{peer_alias}:{port}"
            return url, f"借道同网段主机 `{peer_alias}`（代理 `{url}`）绕过外网限速"
        return None, "已选同网段主机代理，但尚未指定目标主机"

    if mode == "zone_proxy":
        zone_name = (host.get("zone") or "").strip()
        z = zones_by_name.get(zone_name) or {}
        if z.get("proxy_url"):
            url = z["proxy_url"].strip()
            if "://" not in url:
                url = "http://" + url
            return url, f"使用所属网段 `{zone_name}` 统一代理 `{url}`"
        proxy_host = (z.get("proxy_host") or "").strip()
        proxy_port = z.get("proxy_port") or 7890
        if proxy_host:
            peer = hosts_by_alias.get(proxy_host)
            peer_ip = (peer.get("lan_ip") or peer.get("hostname") or proxy_host).strip() if peer else proxy_host
            url = f"http://{peer_ip}:{proxy_port}"
            return url, f"借道网段 `{zone_name}` 出口主机 `{proxy_host}`（代理 `{url}`）绕过外网限速"
        return None, f"已选网段 `{zone_name}` 代理，但该网段尚未配置代理主机/URL"

    return None, "外网直连"


def _format_gpu_spec_summary(live_host):
    if not live_host or live_host.get("status") != "ok" or not live_host.get("gpus"):
        return "待实时探测", None, "nvidia"
    gpus = live_host["gpus"]
    count = len(gpus)
    first = gpus[0]
    name = first.get("name") or "Accelerator"
    total_mb = first.get("memory_total_mb") or 0
    vram_str = f"{total_mb / 1024:.0f}GB" if total_mb >= 1024 else f"{total_mb:.0f}MB"
    vendor = "tpu" if live_host.get("is_tpu") else ("mx" if "metax" in name.lower() or "c500" in name.lower() else "nvidia")
    return f"{count}x {name} ({vram_str})", count, vendor


def _format_disk_summary(live_host, configured_path):
    disk = ((live_host or {}).get("system") or {}).get("disk")
    if not disk or not disk.get("total_bytes"):
        if configured_path and configured_path != "~":
            return f"监控路径 `{configured_path}`", ""
        return "", ""
    free_gb = (disk.get("free_bytes") or 0) / (1024 ** 3)
    total_gb = (disk.get("total_bytes") or 0) / (1024 ** 3)
    mount = disk.get("path") or disk.get("mount") or configured_path or "~"
    return f"`{mount}`（剩余 {free_gb:.1f} GB / 共 {total_gb:.1f} GB）", f"{free_gb:.1f}"


def build_agent_prompt(config_payload, live_hosts=None, preset_id=None, now_ts=None):
    """Render user-customizable Markdown prompt describing cluster topology & allowed GPUs."""
    payload = config_payload or {}
    agent_cfg = payload.get("agent_config") or {}
    webhook_cfg = payload.get("webhook_config") or {}
    zones_list = payload.get("zones") or []
    zones_by_name = {z["name"]: z for z in zones_list if z.get("name")}

    all_remote_hosts = [h for h in (payload.get("hosts") or []) if h.get("enabled", True)]
    hosts_by_alias = {h["alias"]: h for h in all_remote_hosts}

    unified_hosts = []
    if payload.get("monitor_local", True):
        la = agent_cfg.get("local_agent") or {}
        unified_hosts.append({
            "alias": "localhost",
            "hostname": "127.0.0.1",
            "user": os.environ.get("USER") or os.environ.get("USERNAME") or "local",
            "port": 0,
            "is_local": True,
            "disk_path": payload.get("local_disk_path") or "~",
            "zone": la.get("zone") or "",
            "lan_ip": la.get("lan_ip") or "",
            "tailscale_ip": la.get("tailscale_ip") or "",
            "egress_mode": la.get("egress_mode") or "direct",
            "egress_peer": la.get("egress_peer") or "",
            "egress_port": la.get("egress_port") or 7890,
            "egress_proxy_url": la.get("egress_proxy_url") or "",
            "python_env": la.get("python_env") or "",
            "workdir": la.get("workdir") or "",
            "is_ephemeral": False,
            "expires_at": "",
            "agent_enabled": bool(la.get("agent_enabled", False)),
            "allowed_gpus": la.get("allowed_gpus"),
            "agent_note": la.get("agent_note") or "",
        })
    unified_hosts.extend(all_remote_hosts)

    live_by_alias = {h.get("alias"): h for h in (live_hosts or []) if h.get("alias")}

    # Resolve active preset
    target_preset_id = (preset_id if preset_id is not None else agent_cfg.get("active_preset")) or "default"
    active_preset = None
    for p in (agent_cfg.get("presets") or []):
        if p.get("id") == target_preset_id or p.get("name") == target_preset_id:
            active_preset = p
            break

    # Resolve effective prompt options (preset-specific override if enabled, else global prompt_options)
    if active_preset and isinstance(active_preset.get("prompt_options"), dict) and active_preset["prompt_options"].get("override_global"):
        opts = normalize_prompt_options(active_preset["prompt_options"])
    else:
        opts = normalize_prompt_options(agent_cfg.get("prompt_options"))

    preset_label = active_preset["name"] if active_preset else "默认全局配置"
    preset_enabled_set = (
        set(active_preset["enabled_hosts"])
        if active_preset and isinstance(active_preset.get("enabled_hosts"), list)
        else None
    )
    preset_gpu_map = (active_preset.get("host_gpus") or {}) if active_preset else {}

    selected_hosts = []
    for h in unified_hosts:
        alias = h["alias"]
        is_on = (alias in preset_enabled_set) if preset_enabled_set is not None else bool(h.get("agent_enabled", True))
        if not is_on:
            continue
        allowed = preset_gpu_map[alias] if alias in preset_gpu_map else h.get("allowed_gpus")
        if isinstance(allowed, list) and len(allowed) == 0:
            continue
        selected_hosts.append((h, allowed))

    # Master node info
    master_host = agent_cfg.get("master_host") or "localhost"
    master_zone = agent_cfg.get("master_zone") or ""
    if not master_zone:
        if master_host == "localhost":
            master_zone = ((agent_cfg.get("local_agent") or {}).get("zone") or "").strip()
        elif master_host in hosts_by_alias:
            master_zone = (hosts_by_alias[master_host].get("zone") or "").strip()
    master_info = f"`{master_host}`" + (f"（位于 `{master_zone}`）" if master_zone else "")

    now_dt = datetime.fromtimestamp(now_ts) if now_ts else datetime.now()
    export_time = now_dt.strftime("%Y-%m-%d %H:%M")

    # Task note section
    task_note_section = ""
    if active_preset and (active_preset.get("task_note") or "").strip():
        task_note_section = f"## 当前任务要求\n{active_preset['task_note'].strip()}"

    # Notify hint line
    notify_ready = bool(webhook_cfg.get("enabled")) and bool(agent_cfg.get("include_notify_cmd", True))
    notify_line = (
        '- 任务全部完成、遇到异常中断或临时机即将到期时，可执行 `gnvitop --notify "标题" "进展或异常摘要"` 发送通知。'
        if notify_ready else ""
    )

    # Rules section (completely user-editable text!)
    rules_section = ""
    if opts["show_rules"]:
        parts = []
        raw_rules = (opts.get("rules_text") or "").strip()
        if raw_rules:
            parts.append(_render_template(raw_rules, {"notify_line": notify_line}))
        elif notify_line:
            parts.append(notify_line)
        if (agent_cfg.get("extra_rules") or "").strip():
            parts.append(agent_cfg["extra_rules"].strip())
        rules_section = "\n\n".join(p for p in parts if p)

    # Topology section
    topology_section = ""
    if opts["show_topology"]:
        topo_lines = []
        ms_repo = (agent_cfg.get("modelscope_repo") or "").strip()
        if ms_repo:
            topo_lines.append(f"- **ModelScope 中转仓库**：`{ms_repo}`")
        if (agent_cfg.get("transfer_note") or "").strip():
            topo_lines.append(f"- **数据传输说明**：{agent_cfg['transfer_note'].strip()}")

        ordered_zone_names = [z["name"] for z in zones_list]
        for h, _ in selected_hosts:
            zname = (h.get("zone") or "").strip()
            if zname and zname not in ordered_zone_names:
                ordered_zone_names.append(zname)

        if ordered_zone_names:
            topo_lines.append("- **网段与节点归属**：")
            for zname in ordered_zone_names:
                z = zones_by_name.get(zname)
                members = [h["alias"] for h, _ in selected_hosts if (h.get("zone") or "").strip() == zname]
                member_str = "、".join(f"`{m}`" for m in members) if members else "暂无启用节点"
                if z:
                    conn_desc = _CONNECTIVITY_LABELS.get(z.get("connectivity"), z.get("connectivity"))
                    extra = []
                    if z.get("proxy_host"):
                        peer = hosts_by_alias.get(z["proxy_host"])
                        pip = (peer.get("lan_ip") or peer.get("hostname") or z["proxy_host"]) if peer else z["proxy_host"]
                        extra.append(f"同网段代理主机：`{z['proxy_host']}` ({pip}:{z.get('proxy_port', 7890)})")
                    elif z.get("proxy_url"):
                        extra.append(f"网段代理：`{z['proxy_url']}`")
                    if z.get("note"):
                        extra.append(z["note"])
                    extra_str = ("；" + "；".join(extra)) if extra else ""
                    topo_lines.append(f"  - **{zname}**（{member_str}）：{conn_desc}{extra_str}")
                else:
                    topo_lines.append(f"  - **{zname}**（{member_str}）")
        if topo_lines:
            heading = "## 2. 网络拓扑与传输规则" if rules_section else "## 网络拓扑与传输规则"
            topology_section = heading + "\n" + "\n".join(topo_lines)

    # Per-host rendering
    if not selected_hosts:
        hosts_section = "> 当前方案未勾选任何可用服务器。"
    else:
        host_blocks = []
        for h, allowed in selected_hosts:
            alias = h["alias"]
            live = live_by_alias.get(alias)
            gpu_spec, total_gpu_count, vendor = _format_gpu_spec_summary(live)
            zone_name = (h.get("zone") or "").strip() or ("本机" if h.get("is_local") else "未分组")
            zone_and_type = zone_name + (" | 临时租用" if h.get("is_ephemeral") else "")

            # Resolve Tailscale IP (manual -> live auto-detected -> 100.64/10 hostname inference)
            ts_ip = (
                h.get("tailscale_ip")
                or ((live or {}).get("tailscale_ip"))
                or ((live or {}).get("auto_tailscale_ip"))
                or ((live or {}).get("system") or {}).get("tailscale_ip")
                or ""
            ).strip()
            if not ts_ip:
                m_ts = re.match(r"^100\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$", str(h.get("hostname") or "").strip())
                if m_ts and 64 <= int(m_ts.group(1)) <= 127:
                    ts_ip = str(h.get("hostname")).strip()

            # SSH line
            ssh_cmd = "" if h.get("is_local") else f"ssh {alias}"
            ssh_line = ""
            if opts["show_ssh"]:
                details = []
                if h.get("lan_ip"):
                    details.append(f"局域网 IP：`{h['lan_ip']}`")
                if ts_ip and ts_ip != h.get("lan_ip"):
                    details.append(f"Tailscale IP：`{ts_ip}`")
                if not h.get("is_local") and h.get("proxy_jump"):
                    details.append(f"跳板机：`{h['proxy_jump']}`")
                suffix = f"（{'；'.join(details)}）" if details else ""
                if h.get("is_local"):
                    ssh_line = f"- **连接方式**：主控本机直接运行{suffix}"
                else:
                    ssh_line = f"- **SSH 连接**：`{ssh_cmd}`{suffix}"

            # Ephemeral line
            ephemeral_line = ""
            expires_desc = ""
            if h.get("is_ephemeral") or h.get("expires_at"):
                exp_text, rem_h = format_expiry_status(h.get("expires_at"), now_ts=now_ts)
                expires_desc = exp_text
                if opts["show_ephemeral"] and exp_text:
                    if rem_h is not None and rem_h <= 0:
                        ephemeral_line = f"- **租期状态**：{exp_text}（请勿再派发新任务）"
                    else:
                        ephemeral_line = f"- **租期限制**：{exp_text}"

            # Allowed & forbidden GPUs
            allowed_gpus_str = "全部可用"
            forbidden_gpus_str = ""
            gpus_line = ""
            if allowed is None:
                if total_gpu_count:
                    allowed_gpus_str = ", ".join(str(i) for i in range(total_gpu_count))
                    gpus_desc = f"全部可用（`GPU {allowed_gpus_str}`）"
                else:
                    gpus_desc = "全部可用"
                sample_idx = "0"
            else:
                allowed_gpus_str = ", ".join(str(i) for i in allowed)
                forbidden_note = ""
                if total_gpu_count:
                    forbidden = [i for i in range(total_gpu_count) if i not in set(allowed)]
                    if forbidden:
                        forbidden_gpus_str = ", ".join(str(i) for i in forbidden)
                        if opts["show_forbidden_gpus"]:
                            forbidden_note = f"（不可用卡：`GPU {forbidden_gpus_str}`）"
                gpus_desc = f"`GPU {allowed_gpus_str}`{forbidden_note}"
                sample_idx = ",".join(str(i) for i in allowed[:1]) or "0"

            if opts["show_gpus"]:
                gpus_line = f"- **可用显卡**：{gpus_desc}"

            # Environment & Workdir (ONLY emit fields that the user actually filled in!)
            py_env = (h.get("python_env") or "").strip()
            workdir = (h.get("workdir") or "").strip()
            env_line = ""
            if opts["show_env"]:
                env_parts = []
                if py_env:
                    env_parts.append(f"**Python 环境**：`{py_env}`")
                if workdir:
                    env_parts.append(f"**工作目录**：`{workdir}`")
                if env_parts:
                    env_line = "- " + " | ".join(env_parts)

            # Disk info
            disk_desc, disk_free_gb = _format_disk_summary(live, h.get("disk_path"))
            disk_line = f"- **磁盘空间**：{disk_desc}" if (opts["show_disk"] and disk_desc) else ""

            # Proxy / Egress
            proxy_url, proxy_desc = resolve_host_proxy_url(h, zones_by_name, hosts_by_alias)
            proxy_line = ""
            if opts["show_proxy"]:
                if not opts["proxy_only_when_needed"] or proxy_url is not None or (h.get("egress_mode") or "direct") != "direct":
                    proxy_line = f"- **外网与代理**：{proxy_desc}"

            # Note
            agent_note = (h.get("agent_note") or "").strip()
            note_line = f"- **备注**：{agent_note}" if (opts["show_note"] and agent_note) else ""

            # Optional command template block
            cmd_block = ""
            if opts["show_cmd_template"] and (opts.get("cmd_template") or "").strip():
                dev_var = "MACA_VISIBLE_DEVICES" if vendor == "mx" else "CUDA_VISIBLE_DEVICES"
                allowed_hint = "<选定卡号>" if (allowed is None or len(allowed) > 1) else sample_idx
                device_env_prefix = "" if vendor == "tpu" else f"{dev_var}={allowed_hint} "
                proxy_export_line = (
                    f"export HTTP_PROXY={proxy_url} HTTPS_PROXY={proxy_url} "
                    f"http_proxy={proxy_url} https_proxy={proxy_url} NO_PROXY={NO_PROXY_DEFAULT}"
                    if proxy_url else ""
                )
                workdir_cd_line = f"mkdir -p {workdir}/<job_id> && cd {workdir}/<job_id>" if workdir else ""
                cmd_vars = {
                    "alias": alias,
                    "proxy_url": proxy_url or "",
                    "no_proxy": NO_PROXY_DEFAULT,
                    "proxy_export_line": proxy_export_line,
                    "workdir": workdir,
                    "workdir_cd_line": workdir_cd_line,
                    "python_env": py_env,
                    "python_or_default": py_env or "python3",
                    "device_var": dev_var,
                    "allowed_gpus": allowed_gpus_str,
                    "device_env_prefix": device_env_prefix,
                }
                rendered_cmd = _render_template(opts["cmd_template"], cmd_vars)
                if rendered_cmd:
                    indented = "\n".join("  " + ln if ln.strip() else "" for ln in rendered_cmd.splitlines())
                    cmd_block = "- **启动参考**：\n" + indented

            host_vars = {
                "alias": alias,
                "hostname": h.get("hostname") or "",
                "user": h.get("user") or "",
                "port": str(h.get("port") or 22),
                "ssh_cmd": ssh_cmd,
                "lan_ip": h.get("lan_ip") or "",
                "tailscale_ip": ts_ip,
                "zone": zone_name,
                "zone_and_type": zone_and_type,
                "gpu_spec": gpu_spec,
                "allowed_gpus": allowed_gpus_str,
                "forbidden_gpus": forbidden_gpus_str,
                "gpus_desc": gpus_desc,
                "python_env": py_env,
                "workdir": workdir,
                "disk_info": disk_desc,
                "disk_free_gb": disk_free_gb,
                "proxy_url": proxy_url or "",
                "proxy_desc": proxy_desc,
                "expires_desc": expires_desc,
                "agent_note": agent_note,
                # Pre-formatted smart lines (empty string if toggled off or empty -> auto-removed!)
                "ssh_line": ssh_line,
                "ephemeral_line": ephemeral_line,
                "gpus_line": gpus_line,
                "env_line": env_line,
                "disk_line": disk_line,
                "proxy_line": proxy_line,
                "note_line": note_line,
                "cmd_block": cmd_block,
            }
            rendered_host = _render_template(opts["host_template"], host_vars)
            if rendered_host:
                host_blocks.append(rendered_host)

        hosts_section = "\n\n".join(host_blocks)

    doc_vars = {
        "preset_name": preset_label,
        "export_time": export_time,
        "master_host": master_host,
        "master_zone": master_zone,
        "master_info": master_info,
        "modelscope_repo": (agent_cfg.get("modelscope_repo") or "").strip(),
        "transfer_note": (agent_cfg.get("transfer_note") or "").strip(),
        "extra_rules": (agent_cfg.get("extra_rules") or "").strip(),
        "notify_line": notify_line,
        "task_note_section": task_note_section,
        "rules_section": rules_section,
        "topology_section": topology_section,
        "host_count": str(len(selected_hosts)),
        "hosts_section": hosts_section,
    }
    final_md = _render_template(opts["doc_template"], doc_vars)
    return final_md.rstrip() + "\n"


def write_agent_prompt_file(config_payload, live_hosts=None, preset_id=None, target_path=None):
    """Generate and persist the Markdown prompt file, returning the absolute path written."""
    agent_cfg = (config_payload or {}).get("agent_config") or {}
    path = os.path.expanduser(str(target_path or agent_cfg.get("auto_export_path") or "~/.gnvitop/CLUSTER_PROMPT.md"))
    markdown = build_agent_prompt(config_payload, live_hosts=live_hosts, preset_id=preset_id)
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(markdown)
    return os.path.abspath(path)
