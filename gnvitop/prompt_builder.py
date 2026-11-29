"""Structured Markdown prompt builder for Agent cluster scheduling."""

from datetime import datetime, timezone
import os


NO_PROXY_DEFAULT = "localhost,127.0.0.1,192.168.0.0/16,10.0.0.0/8,172.16.0.0/12,100.64.0.0/10"

_CONNECTIVITY_LABELS = {
    "lan": "与主控同局域网直连（高速内网互通，可直接 rsync 传输大文件）",
    "tailscale": "跨网段 Tailscale 互联（带宽有限，仅限 SSH 控制、轻量代码与日志传输；大文件请走 ModelScope）",
    "public": "公网 / 外部 SSH 连接（注意带宽与租期限制，大权重建议通过 ModelScope 中转）",
}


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
        return f"http://127.0.0.1:{port}", f"SSH 反向隧道代理（本机映射端口 127.0.0.1:{port}）"

    if mode == "custom_proxy":
        url = (host.get("egress_proxy_url") or "").strip()
        if url and "://" not in url:
            url = "http://" + url
        return (url or None), (f"自定义代理（{url}）" if url else "未填写自定义代理地址")

    if mode == "peer_proxy":
        peer_alias = (host.get("egress_peer") or "").strip()
        port = host.get("egress_port") or 7890
        peer = hosts_by_alias.get(peer_alias)
        if peer:
            peer_ip = (peer.get("lan_ip") or peer.get("hostname") or peer_alias).strip()
            url = f"http://{peer_ip}:{port}"
            return url, f"借道同网段主机 `{peer_alias}`（{url}）绕过外网限速"
        if peer_alias:
            url = f"http://{peer_alias}:{port}"
            return url, f"借道同网段主机 `{peer_alias}`（{url}）绕过外网限速"
        return None, "已选同网段主机代理，但尚未指定目标主机"

    if mode == "zone_proxy":
        zone_name = (host.get("zone") or "").strip()
        z = zones_by_name.get(zone_name) or {}
        if z.get("proxy_url"):
            url = z["proxy_url"].strip()
            if "://" not in url:
                url = "http://" + url
            return url, f"使用所属网段 `{zone_name}` 统一代理（{url}）"
        proxy_host = (z.get("proxy_host") or "").strip()
        proxy_port = z.get("proxy_port") or 7890
        if proxy_host:
            peer = hosts_by_alias.get(proxy_host)
            peer_ip = (peer.get("lan_ip") or peer.get("hostname") or proxy_host).strip() if peer else proxy_host
            url = f"http://{peer_ip}:{proxy_port}"
            return url, f"借道网段 `{zone_name}` 出口主机 `{proxy_host}`（{url}）绕过外网限速"
        return None, f"已选网段 `{zone_name}` 代理，但该网段尚未配置代理主机/URL"

    return None, "外网直连"


def _format_gpu_spec_summary(live_host):
    if not live_host or live_host.get("status") != "ok" or not live_host.get("gpus"):
        return "待实时探测（执行 `gnvitop --agent` 查看）", None, "nvidia"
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
        return f"监控路径 `{configured_path or '~'}`"
    free_gb = (disk.get("free_bytes") or 0) / (1024 ** 3)
    total_gb = (disk.get("total_bytes") or 0) / (1024 ** 3)
    mount = disk.get("path") or disk.get("mount") or configured_path or "~"
    return f"`{mount}`（当前剩余 {free_gb:.1f} GB / 共 {total_gb:.1f} GB）"


def build_agent_prompt(config_payload, live_hosts=None, preset_id=None, now_ts=None):
    """Render a clean, unambiguous Markdown prompt describing cluster topology & allowed GPUs."""
    payload = config_payload or {}
    agent_cfg = payload.get("agent_config") or {}
    webhook_cfg = payload.get("webhook_config") or {}
    zones_list = payload.get("zones") or []
    zones_by_name = {z["name"]: z for z in zones_list if z.get("name")}

    all_remote_hosts = [h for h in (payload.get("hosts") or []) if h.get("enabled", True)]
    hosts_by_alias = {h["alias"]: h for h in all_remote_hosts}

    # Build unified candidate list (optional localhost + remote hosts)
    unified_hosts = []
    if payload.get("monitor_local", True):
        la = agent_cfg.get("local_agent") or {}
        local_entry = {
            "alias": "localhost",
            "hostname": "127.0.0.1",
            "user": os.environ.get("USER") or os.environ.get("USERNAME") or "local",
            "port": 0,
            "is_local": True,
            "disk_path": payload.get("local_disk_path") or "~",
            "zone": la.get("zone") or "",
            "lan_ip": la.get("lan_ip") or "",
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
        }
        unified_hosts.append(local_entry)
    unified_hosts.extend(all_remote_hosts)

    live_by_alias = {h.get("alias"): h for h in (live_hosts or []) if h.get("alias")}

    # Resolve active preset
    target_preset_id = (preset_id if preset_id is not None else agent_cfg.get("active_preset")) or "default"
    active_preset = None
    for p in (agent_cfg.get("presets") or []):
        if p.get("id") == target_preset_id or p.get("name") == target_preset_id:
            active_preset = p
            break

    preset_label = active_preset["name"] if active_preset else "默认全局配置"
    preset_enabled_set = (
        set(active_preset["enabled_hosts"])
        if active_preset and isinstance(active_preset.get("enabled_hosts"), list)
        else None
    )
    preset_gpu_map = (active_preset.get("host_gpus") or {}) if active_preset else {}

    # Filter hosts enabled for Agent in this preset and resolve allowed GPUs
    selected_hosts = []
    for h in unified_hosts:
        alias = h["alias"]
        is_on = (alias in preset_enabled_set) if preset_enabled_set is not None else bool(h.get("agent_enabled", True))
        if not is_on:
            continue
        allowed = preset_gpu_map[alias] if alias in preset_gpu_map else h.get("allowed_gpus")
        if isinstance(allowed, list) and len(allowed) == 0:
            # Explicitly 0 GPUs allowed on this machine -> skip from usable list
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

    now_dt = datetime.fromtimestamp(now_ts) if now_ts else datetime.now()
    lines = []
    lines.append(f"# 算力集群调度说明（当前方案：{preset_label}）")
    master_desc = f"`{master_host}`" + (f"（所属网段：`{master_zone}`）" if master_zone else "")
    lines.append(f"> 导出时间：{now_dt.strftime('%Y-%m-%d %H:%M')} | 主控节点：{master_desc} | 任务模式：单机独立运行（禁止跨机分布式通信）")
    lines.append("")

    if active_preset and active_preset.get("task_note"):
        lines.append("## 0. 当前任务专项说明")
        lines.append(active_preset["task_note"].strip())
        lines.append("")

    # Section 1: Core rules
    lines.append("## 1. 核心操作铁律（必须严格遵守）")
    lines.append(
        "1. **动静双重选卡确认**：下方清单列出的是**人为授权允许使用的卡号上限**。"
        "每次派发新任务前，你必须先在主控机执行 `gnvitop --agent`（或 `ssh <别名> nvidia-smi`）检查实时占用，"
        "仅在目标卡**属于允许卡号、且当前显存占用 < 10%、无其他用户进程**时才可分配。"
    )
    lines.append(
        "2. **强制硬件隔离环境变量**：启动任何训练或推理命令时，必须显式加上下方各机器给出的 "
        "`CUDA_VISIBLE_DEVICES=<选定的允许卡号>`（沐曦卡使用 `MACA_VISIBLE_DEVICES`），严禁不设该变量直接裸跑而误占他人显卡。"
    )
    lines.append(
        "3. **后台守护防断连**：所有远程任务必须使用 `tmux` 或 `nohup` 在远端后台启动，"
        "将标准输出与错误重定向到工作目录下的 `<job_id>/train.log`，并记录远端 PID 与退出码，严禁依赖长连接前台阻塞等待。"
    )
    lines.append(
        "4. **维护本地任务台账**：分发、巡检和回收结果时，请在本地维护一份任务记录（机器别名、物理卡号、tmux 会话名、工作目录、当前状态与核心指标），"
        "避免重复往同一张刚启动还在加载数据的卡上派发任务。"
    )
    notify_ready = bool(webhook_cfg.get("enabled")) and bool(agent_cfg.get("include_notify_cmd", True))
    if notify_ready:
        lines.append(
            '5. **关键节点主动通知**：当一批训练任务全部完成、发现异常崩溃/OOM/Loss NaN 需要人工介入、或临时租用机即将到期时，'
            '请在主控机执行 `gnvitop --notify "标题" "具体进展或异常摘要"` 发送实时推送通知。'
        )
    if agent_cfg.get("extra_rules"):
        lines.append("")
        lines.append("### 补充全局约定")
        lines.append(agent_cfg["extra_rules"].strip())
    lines.append("")

    # Section 2: Network topology & data transfer
    lines.append("## 2. 网络拓扑、外网借道与数据传输规则")
    ms_repo = (agent_cfg.get("modelscope_repo") or "").strip()
    if ms_repo:
        lines.append(f"- **ModelScope 数据/权重中转仓库**：`{ms_repo}`")
    if agent_cfg.get("transfer_note"):
        lines.append(f"- **数据传输总则**：{agent_cfg['transfer_note'].strip()}")

    # Collect zones referenced by config or selected hosts
    ordered_zone_names = [z["name"] for z in zones_list]
    for h, _ in selected_hosts:
        zname = (h.get("zone") or "").strip()
        if zname and zname not in ordered_zone_names:
            ordered_zone_names.append(zname)

    if ordered_zone_names:
        lines.append("- **各网段互联关系**：")
        for zname in ordered_zone_names:
            z = zones_by_name.get(zname)
            members = [h["alias"] for h, _ in selected_hosts if (h.get("zone") or "").strip() == zname]
            member_str = "、".join(f"`{m}`" for m in members) if members else "暂无启用机器"
            if z:
                conn_desc = _CONNECTIVITY_LABELS.get(z.get("connectivity"), z.get("connectivity"))
                extra = []
                if z.get("proxy_host"):
                    peer = hosts_by_alias.get(z["proxy_host"])
                    pip = (peer.get("lan_ip") or peer.get("hostname") or z["proxy_host"]) if peer else z["proxy_host"]
                    extra.append(f"同网段代理主机：`{z['proxy_host']}` ({pip}:{z.get('proxy_port', 7890)})")
                elif z.get("proxy_url"):
                    extra.append(f"网段统一代理：`{z['proxy_url']}`")
                if z.get("note"):
                    extra.append(z["note"])
                extra_str = ("；" + "；".join(extra)) if extra else ""
                lines.append(f"  - **{zname}**（可用节点：{member_str}）：{conn_desc}{extra_str}")
            else:
                lines.append(f"  - **{zname}**（可用节点：{member_str}）")
    lines.append("")

    # Section 3: Detailed per-server cards
    lines.append(f"## 3. 本次可用服务器与显卡清单（共 {len(selected_hosts)} 台）")
    if not selected_hosts:
        lines.append("> ⚠️ 当前预设下未勾选任何可用服务器，请在 gnvitop「Agent 提示词」界面勾选启用后再试。")
        lines.append("")
        return "\n".join(lines)

    lines.append("")
    for h, allowed in selected_hosts:
        alias = h["alias"]
        live = live_by_alias.get(alias)
        gpu_spec, total_gpu_count, vendor = _format_gpu_spec_summary(live)
        zone_tag = h.get("zone") or ("本机" if h.get("is_local") else "未分组")
        ephemeral_tag = " | 临时租用" if h.get("is_ephemeral") else ""
        lines.append(f"### [{alias}]（{zone_tag}{ephemeral_tag} | {gpu_spec}）")

        if h.get("is_local"):
            lines.append("- **执行方式**：主控本机直接执行（无需 SSH）")
        else:
            ssh_cmd = f"ssh {alias}"
            conn_details = []
            if h.get("lan_ip"):
                conn_details.append(f"同网段局域网 IP：`{h['lan_ip']}`")
            if h.get("proxy_jump"):
                conn_details.append(f"跳板机：`{h['proxy_jump']}`")
            detail_suffix = f"（{'；'.join(conn_details)}）" if conn_details else ""
            lines.append(f"- **SSH 连接**：`{ssh_cmd}`{detail_suffix}")

        # Ephemeral warning
        if h.get("is_ephemeral") or h.get("expires_at"):
            exp_text, rem_h = format_expiry_status(h.get("expires_at"), now_ts=now_ts)
            if exp_text:
                if rem_h is not None and rem_h <= 0:
                    lines.append(f"- **租期状态**：{exp_text} —— **请勿再向此节点派发新任务！**")
                else:
                    lines.append(f"- **租期限制**：{exp_text}，请合理预估训练时长，跑完立即将权重上传 ModelScope 并拉回日志。")

        # Allowed vs forbidden GPUs
        if allowed is None:
            if total_gpu_count:
                idx_str = ", ".join(str(i) for i in range(total_gpu_count))
                lines.append(f"- **允许使用的卡**：全部可用（`GPU {idx_str}`，使用前仍需核对实时空闲）")
                sample_idx = "0"
            else:
                lines.append("- **允许使用的卡**：全部可用（使用前需核对实时空闲）")
                sample_idx = "0"
        else:
            allowed_str = ", ".join(str(i) for i in allowed)
            forbidden_note = ""
            if total_gpu_count:
                forbidden = [i for i in range(total_gpu_count) if i not in set(allowed)]
                if forbidden:
                    f_str = ", ".join(str(i) for i in forbidden)
                    forbidden_note = f"（⚠️ **严禁使用 `GPU {f_str}`**，即使空闲也不可触碰）"
            lines.append(f"- **允许使用的卡**：仅限 `GPU {allowed_str}`{forbidden_note}")
            sample_idx = ",".join(str(i) for i in allowed[:1]) or "0"

        # Env, workdir, disk
        py_env = h.get("python_env") or "python3"
        workdir = h.get("workdir") or h.get("disk_path") or "~/agent_runs"
        disk_desc = _format_disk_summary(live, h.get("disk_path"))
        lines.append(f"- **Python 环境**：`{py_env}` | **推荐工作目录**：`{workdir}` | **磁盘**：{disk_desc}")

        # Network / Egress proxy
        proxy_url, proxy_desc = resolve_host_proxy_url(h, zones_by_name, hosts_by_alias)
        lines.append(f"- **外网与代理说明**：{proxy_desc}")

        if h.get("agent_note"):
            lines.append(f"- **机器特别备注**：{h['agent_note']}")

        # Ready-to-use command template
        dev_var = "MACA_VISIBLE_DEVICES" if vendor == "mx" else "CUDA_VISIBLE_DEVICES"
        allowed_hint = "<从允许卡号中选>" if (allowed is None or len(allowed) > 1) else sample_idx
        lines.append("- **标准启动模板**：")
        lines.append("  ```bash")
        if proxy_url:
            lines.append(
                f"  export HTTP_PROXY={proxy_url} HTTPS_PROXY={proxy_url} "
                f"http_proxy={proxy_url} https_proxy={proxy_url} NO_PROXY={NO_PROXY_DEFAULT}"
            )
        lines.append(f"  mkdir -p {workdir}/<job_id> && cd {workdir}/<job_id>")
        if vendor == "tpu":
            lines.append(f"  nohup {py_env} <train_script.py> > train.log 2>&1 &")
        else:
            lines.append(f"  {dev_var}={allowed_hint} nohup {py_env} <train_script.py> > train.log 2>&1 &")
        lines.append("  ```")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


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
