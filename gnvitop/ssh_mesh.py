"""SSH passwordless connectivity matrix prober & one-click key/config provisioner."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import os
import re
import shlex
import subprocess


_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0

_BEGIN_MARKER_FMT = "# BEGIN GNVITOP MANAGED: {alias}"
_END_MARKER_FMT = "# END GNVITOP MANAGED: {alias}"


def _is_rfc1918_ipv4(addr):
    m = re.match(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$", str(addr or "").strip())
    if not m:
        return False
    a, b = int(m.group(1)), int(m.group(2))
    return a == 10 or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168)


def _is_tailscale_ipv4(addr):
    m = re.match(r"^100\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$", str(addr or "").strip())
    return bool(m and 64 <= int(m.group(1)) <= 127)


def resolve_target_for_source(source_host, target_host):
    """Determine best (connect_host, port, user, proxy_jump) from source_host to target_host."""
    src_zone = (source_host.get("zone") or "").strip()
    dst_zone = (target_host.get("zone") or "").strip()
    same_lan = (
        bool(src_zone)
        and src_zone == dst_zone
        and not source_host.get("is_ephemeral")
        and not target_host.get("is_ephemeral")
    )
    raw_hostname = (target_host.get("hostname") or target_host.get("alias") or "").strip()
    target_ts = (target_host.get("tailscale_ip") or "").strip()
    source_has_ts = bool((source_host.get("tailscale_ip") or "").strip() or _is_tailscale_ipv4(source_host.get("hostname")))

    if same_lan and (target_host.get("lan_ip") or "").strip():
        connect_host = target_host["lan_ip"].strip()
    elif not same_lan and target_ts and (_is_rfc1918_ipv4(raw_hostname) or source_has_ts):
        connect_host = target_ts
    else:
        connect_host = raw_hostname
    port = int(target_host.get("port") or 22)
    user = (target_host.get("user") or "").strip() or None
    proxy_jump = (target_host.get("proxy_jump") or "").strip() or None
    if proxy_jump and proxy_jump == source_host.get("alias"):
        proxy_jump = None
    return connect_host, port, user, proxy_jump


def upsert_managed_ssh_config_text(existing_text, blocks_by_alias):
    """Idempotently insert or update managed Host blocks without touching user-written entries."""
    content = str(existing_text or "")
    for alias, block in blocks_by_alias.items():
        begin_tag = _BEGIN_MARKER_FMT.format(alias=alias)
        end_tag = _END_MARKER_FMT.format(alias=alias)
        pattern = re.compile(
            re.escape(begin_tag) + r"[\s\S]*?" + re.escape(end_tag) + r"\n?",
            re.MULTILINE,
        )
        wrapped = f"{begin_tag}\n{block.rstrip()}\n{end_tag}\n"
        if pattern.search(content):
            content = pattern.sub(wrapped, content, count=1)
        else:
            if content and not content.endswith("\n"):
                content += "\n"
            if content and not content.endswith("\n\n"):
                content += "\n"
            content += wrapped
    return content


def format_ssh_host_block(alias, connect_host, port=22, user=None, proxy_jump=None):
    lines = [f"Host {alias}", f"    HostName {connect_host}"]
    if user:
        lines.append(f"    User {user}")
    if port and int(port) != 22:
        lines.append(f"    Port {int(port)}")
    if proxy_jump:
        lines.append(f"    ProxyJump {proxy_jump}")
    lines.append("    StrictHostKeyChecking accept-new")
    return "\n".join(lines)


def _classify_ssh_failure(stderr_text):
    lower = str(stderr_text or "").lower()
    auth_Hints = (
        "permission denied",
        "publickey",
        "password:",
        "authentication failed",
        "host key verification failed",
        "keyboard-interactive",
    )
    if any(k in lower for k in auth_Hints):
        return "auth_needed", "网络可达，尚未授权免密公钥"
    if "timed out" in lower or "timeout" in lower:
        return "unreachable", "连接超时（跨网段未互通）"
    if "no route to host" in lower or "network is unreachable" in lower:
        return "unreachable", "网络不可达（跨网段隔离）"
    if "connection refused" in lower:
        return "unreachable", "目标端口拒绝连接"
    if "could not resolve" in lower or "name or service not known" in lower:
        return "unreachable", "无法解析主机名"
    short = str(stderr_text or "").strip().splitlines()[-1:] or ["无法免密连接"]
    return "unreachable", short[0][:100]


def _build_Nodes(config_payload):
    """Return ordered list of node dicts (optional localhost + enabled remote hosts)."""
    payload = config_payload or {}
    agent_cfg = payload.get("agent_config") or {}
    la = agent_cfg.get("local_agent") or {}
    nodes = []
    if payload.get("monitor_local", True) or agent_cfg.get("master_host") == "localhost":
        nodes.append({
            "alias": "localhost",
            "hostname": "127.0.0.1",
            "port": 22,
            "user": os.environ.get("USER") or os.environ.get("USERNAME") or "",
            "is_local": True,
            "zone": la.get("zone") or "",
            "lan_ip": la.get("lan_ip") or "",
            "tailscale_ip": la.get("tailscale_ip") or "",
            "is_ephemeral": False,
        })
    for h in (payload.get("hosts") or []):
        if h.get("enabled", True) and h.get("alias"):
            nodes.append(dict(h))
    return nodes


def _probe_from_local_to_target(source_node, target_node):
    """Run local OpenSSH binary in BatchMode to test passwordless access from localhost."""
    ssh_bin = "ssh"
    if os.name == "nt":
        win_ssh = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "OpenSSH", "ssh.exe")
        if os.path.isfile(win_ssh):
            ssh_bin = win_ssh

    alias = target_node["alias"]
    base_opts = [
        "-o", "BatchMode=yes",
        "-o", "PasswordAuthentication=no",
        "-o", "KbdInteractiveAuthentication=no",
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", "ConnectTimeout=3",
    ]
    # 1. Try alias via ~/.ssh/config
    try:
        r1 = subprocess.run(
            [ssh_bin, *base_opts, alias, "echo GNV_ALIAS_OK"],
            capture_output=True, text=True, timeout=6, creationflags=_WIN_NO_WINDOW,
        )
        if "GNV_ALIAS_OK" in (r1.stdout or ""):
            return {"status": "alias_ok", "detail": f"本机可直接免密执行 ssh {alias}"}
    except Exception:
        pass

    # 2. Try direct endpoint
    connect_host, port, user, proxy_jump = resolve_target_for_source(source_node, target_node)
    dest = f"{user}@{connect_host}" if user else connect_host
    cmd = [ssh_bin, *base_opts, "-p", str(port)]
    if proxy_jump:
        cmd += ["-J", proxy_jump]
    cmd += [dest, "echo GNV_DIRECT_OK"]
    try:
        r2 = subprocess.run(
            cmd, capture_output=True, text=True, timeout=6, creationflags=_WIN_NO_WINDOW,
        )
        if "GNV_DIRECT_OK" in (r2.stdout or ""):
            return {"status": "ip_ok", "detail": f"密钥已通 ({dest}:{port})，但 ~/.ssh/config 缺少 Host {alias}"}
        st, msg = _classify_ssh_failure(r2.stderr)
        return {"status": st, "detail": msg}
    except subprocess.TimeoutExpired:
        return {"status": "unreachable", "detail": "连接超时"}
    except Exception as e:
        return {"status": "unreachable", "detail": str(e)[:100]}


def _probe_from_remote_source(source_node, target_nodes, hosts_by_alias, ssh_exec):
    """Run one parallel bash batch script on remote source_node to test all target_nodes fast."""
    if not target_nodes:
        return {}

    subscripts = []
    for idx, tgt in enumerate(target_nodes):
        t_alias = tgt["alias"]
        connect_host, port, user, proxy_jump = resolve_target_for_source(source_node, tgt)
        dest = f"{user}@{connect_host}" if user else connect_host
        jump_arg = f"-J {shlex.quote(proxy_jump)} " if proxy_jump else ""
        # Subshell per target running concurrently on source_node
        snippet = (
            f"(\n"
            f"  opts='-o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o StrictHostKeyChecking=accept-new -o ConnectTimeout=3'\n"
            f"  out1=$(ssh $opts {shlex.quote(t_alias)} 'echo GNV_ALIAS_OK' 2>/dev/null)\n"
            f"  if printf '%s' \"$out1\" | grep -q 'GNV_ALIAS_OK'; then\n"
            f"    printf 'GNVRES|{idx}|alias_ok|ok\\n'\n"
            f"  else\n"
            f"    errf=$(mktemp /tmp/gnv_probe.XXXXXX 2>/dev/null || echo /tmp/gnv_p_{idx}_$$)\n"
            f"    out2=$(ssh $opts {jump_arg}-p {int(port)} {shlex.quote(dest)} 'echo GNV_DIRECT_OK' 2>\"$errf\")\n"
            f"    if printf '%s' \"$out2\" | grep -q 'GNV_DIRECT_OK'; then\n"
            f"      printf 'GNVRES|{idx}|ip_ok|{dest}:{int(port)}\\n'\n"
            f"    else\n"
            f"      errtxt=$(tr '\\r\\n|' '   ' < \"$errf\" 2>/dev/null | head -c 180)\n"
            f"      printf 'GNVRES|{idx}|fail|%s\\n' \"$errtxt\"\n"
            f"    fi\n"
            f"    rm -f \"$errf\" 2>/dev/null\n"
            f"  fi\n"
            f") &"
        )
        subscripts.append(snippet)

    batch_script = "\n".join(subscripts) + "\nwait\n"
    try:
        _, stdout, _ = ssh_exec(
            source_node,
            "bash -c " + shlex.quote(batch_script),
            hosts_by_alias=hosts_by_alias,
            timeout=25,
        )
    except Exception as e:
        return {
            tgt["alias"]: {"status": "source_offline", "detail": f"无法登录源节点 {source_node['alias']}: {e}"}
            for tgt in target_nodes
        }

    results = {}
    for line in stdout.splitlines():
        if not line.startswith("GNVRES|"):
            continue
        parts = line.split("|", 3)
        if len(parts) < 4 or not parts[1].isdigit():
            continue
        t_idx = int(parts[1])
        if not (0 <= t_idx < len(target_nodes)):
            continue
        t_alias = target_nodes[t_idx]["alias"]
        code, detail = parts[2], parts[3].strip()
        if code == "alias_ok":
            results[t_alias] = {"status": "alias_ok", "detail": f"在 {source_node['alias']} 上可直接免密 ssh {t_alias}"}
        elif code == "ip_ok":
            results[t_alias] = {"status": "ip_ok", "detail": f"密钥已通 ({detail})，缺少 ~/.ssh/config Host {t_alias}"}
        else:
            st, msg = _classify_ssh_failure(detail)
            results[t_alias] = {"status": st, "detail": msg}

    for tgt in target_nodes:
        if tgt["alias"] not in results:
            results[tgt["alias"]] = {"status": "unreachable", "detail": "探测未返回结果"}
    return results


def probe_ssh_mesh(config_payload, ssh_exec, scope="master", source_filter=None):
    """Probe passwordless SSH connectivity across nodes.

    scope:
      - 'master': master_host -> all remote hosts
      - 'same_zone': pairs sharing the same non-empty zone
      - 'all': full N x N matrix across all nodes
    """
    nodes = _build_Nodes(config_payload)
    nodes_by_alias = {n["alias"]: n for n in nodes}
    remote_hosts = [n for n in nodes if not n.get("is_local")]
    hosts_by_alias = {h["alias"]: h for h in remote_hosts}
    master_alias = ((config_payload or {}).get("agent_config") or {}).get("master_host") or "localhost"

    if source_filter:
        sources = [nodes_by_alias[a] for a in source_filter if a in nodes_by_alias]
    elif scope == "master":
        sources = [nodes_by_alias[master_alias]] if master_alias in nodes_by_alias else nodes[:1]
    else:
        sources = list(nodes)

    # Targets are always remote SSH servers (localhost isn't a remote SSH target)
    targets_by_source = {}
    for src in sources:
        s_alias = src["alias"]
        if scope == "same_zone" and not source_filter:
            sz = (src.get("zone") or "").strip()
            tgts = [t for t in remote_hosts if t["alias"] != s_alias and sz and (t.get("zone") or "").strip() == sz]
        else:
            tgts = [t for t in remote_hosts if t["alias"] != s_alias]
        if tgts:
            targets_by_source[s_alias] = tgts

    matrix = {}  # src_alias -> { dst_alias -> {status, detail} }
    with ThreadPoolExecutor(max_workers=min(12, max(1, len(targets_by_source)))) as pool:
        futs = {}
        for s_alias, tgts in targets_by_source.items():
            src_node = nodes_by_alias[s_alias]
            if src_node.get("is_local"):
                def _run_local(sn=src_node, ts=tgts):
                    out = {}
                    with ThreadPoolExecutor(max_workers=min(8, len(ts))) as lp:
                        sub = {lp.submit(_probe_from_local_to_target, sn, t): t["alias"] for t in ts}
                        for sf in as_completed(sub):
                            out[sub[sf]] = sf.result()
                    return out
                futs[pool.submit(_run_local)] = s_alias
            else:
                futs[pool.submit(_probe_from_remote_source, src_node, tgts, hosts_by_alias, ssh_exec)] = s_alias

        for fut in as_completed(futs):
            s_alias = futs[fut]
            try:
                matrix[s_alias] = fut.result()
            except Exception as e:
                matrix[s_alias] = {
                    t["alias"]: {"status": "source_offline", "detail": str(e)}
                    for t in targets_by_source[s_alias]
                }

    node_Meta = [
        {
            "alias": n["alias"],
            "zone": n.get("zone") or "",
            "lan_ip": n.get("lan_ip") or "",
            "tailscale_ip": n.get("tailscale_ip") or "",
            "is_local": bool(n.get("is_local")),
            "is_master": n["alias"] == master_alias,
            "is_ephemeral": bool(n.get("is_ephemeral")),
        }
        for n in nodes
    ]
    return {
        "master_host": master_alias,
        "scope": scope,
        "nodes": node_Meta,
        "targets": [h["alias"] for h in remote_hosts],
        "matrix": matrix,
    }


def _ensure_local_pubkey():
    ssh_dir = os.path.expanduser("~/.ssh")
    os.makedirs(ssh_dir, exist_ok=True)
    for name in ("id_ed25519.pub", "id_rsa.pub"):
        p = os.path.join(ssh_dir, name)
        if os.path.isfile(p):
            with open(p, "r", encoding="utf-8") as f:
                key = f.read().strip()
            if key:
                return key
    key_base = os.path.join(ssh_dir, "id_ed25519")
    keygen = "ssh-keygen"
    if os.name == "nt":
        win_kg = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "OpenSSH", "ssh-keygen.exe")
        if os.path.isfile(win_kg):
            keygen = win_kg
    subprocess.run(
        [keygen, "-t", "ed25519", "-N", "", "-f", key_base],
        capture_output=True, text=True, timeout=15, creationflags=_WIN_NO_WINDOW, check=True,
    )
    with open(key_base + ".pub", "r", encoding="utf-8") as f:
        return f.read().strip()


def _ensure_remote_pubkey(source_node, hosts_by_alias, ssh_exec):
    script = (
        "umask 077; mkdir -p ~/.ssh && chmod 700 ~/.ssh; "
        "if [ -s ~/.ssh/id_ed25519.pub ]; then cat ~/.ssh/id_ed25519.pub; "
        "elif [ -s ~/.ssh/id_rsa.pub ]; then cat ~/.ssh/id_rsa.pub; "
        "else ssh-keygen -t ed25519 -N '' -f ~/.ssh/id_ed25519 >/dev/null 2>&1 && cat ~/.ssh/id_ed25519.pub; fi"
    )
    rc, out, err = ssh_exec(source_node, "bash -c " + shlex.quote(script), hosts_by_alias=hosts_by_alias, timeout=20)
    pubkey = (out or "").strip().splitlines()[-1].strip() if (out or "").strip() else ""
    if rc != 0 or not pubkey.startswith("ssh-"):
        raise RuntimeError(f"获取源节点 {source_node['alias']} 公钥失败: {err or out}")
    return pubkey


def _append_authorized_keys_on_target(target_node, pubkeys, hosts_by_alias, ssh_exec):
    script = (
        "umask 077; mkdir -p ~/.ssh && chmod 700 ~/.ssh; "
        "touch ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys; "
        "while IFS= read -r k; do "
        "  [ -z \"$k\" ] && continue; "
        "  grep -qxF \"$k\" ~/.ssh/authorized_keys 2>/dev/null || printf '%s\\n' \"$k\" >> ~/.ssh/authorized_keys; "
        "done"
    )
    stdin_payload = "\n".join(k.strip() for k in pubkeys if k.strip()) + "\n"
    rc, out, err = ssh_exec(
        target_node,
        "bash -c " + shlex.quote(script),
        hosts_by_alias=hosts_by_alias,
        timeout=20,
        stdin_data=stdin_payload,
    )
    if rc != 0:
        raise RuntimeError(f"写入目标节点 {target_node['alias']} authorized_keys 失败: {err or out}")


def _sync_blocks_to_source_ssh_config(source_node, blocks_by_alias, hosts_by_alias, ssh_exec):
    if not blocks_by_alias:
        return
    if source_node.get("is_local"):
        cfg_path = os.path.expanduser("~/.ssh/config")
        os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
        existing = ""
        if os.path.isfile(cfg_path):
            with open(cfg_path, "r", encoding="utf-8", errors="replace") as f:
                existing = f.read()
        updated = upsert_managed_ssh_config_text(existing, blocks_by_alias)
        with open(cfg_path, "w", encoding="utf-8") as f:
            f.write(updated)
        try:
            os.chmod(cfg_path, 0o600)
        except OSError:
            pass
        return

    read_cmd = "bash -c 'umask 077; mkdir -p ~/.ssh && chmod 700 ~/.ssh; [ -f ~/.ssh/config ] && cat ~/.ssh/config || true'"
    rc, existing, err = ssh_exec(source_node, read_cmd, hosts_by_alias=hosts_by_alias, timeout=15)
    if rc != 0:
        raise RuntimeError(f"读取 {source_node['alias']} ~/.ssh/config 失败: {err}")
    updated = upsert_managed_ssh_config_text(existing, blocks_by_alias)
    write_cmd = "bash -c 'umask 077; cat > ~/.ssh/config && chmod 600 ~/.ssh/config'"
    rc2, _, err2 = ssh_exec(
        source_node, write_cmd, hosts_by_alias=hosts_by_alias, timeout=15, stdin_data=updated
    )
    if rc2 != 0:
        raise RuntimeError(f"更新 {source_node['alias']} ~/.ssh/config 失败: {err2}")


def provision_ssh_trust(config_payload, pairs, ssh_exec, sync_ssh_config=True):
    """Authorize source->target SSH keys and optionally sync Host blocks to source ~/.ssh/config.

    pairs: list of {"source": alias, "target": alias}
    """
    nodes = _build_Nodes(config_payload)
    nodes_by_alias = {n["alias"]: n for n in nodes}
    hosts_by_alias = {n["alias"]: n for n in nodes if not n.get("is_local")}

    valid_pairs = []
    seen = set()
    for p in (pairs or []):
        if not isinstance(p, dict):
            continue
        s = str(p.get("source") or "").strip()
        t = str(p.get("target") or "").strip()
        if not s or not t or s == t or (s, t) in seen:
            continue
        if s not in nodes_by_alias or t not in hosts_by_alias:
            continue
        seen.add((s, t))
        valid_pairs.append((s, t))

    if not valid_pairs:
        return {"ok": False, "error": "没有有效的源节点 → 目标节点配对", "results": []}

    # 1. Collect public keys per unique source
    pubkeys_by_source = {}
    source_errors = {}
    for s_alias in {s for s, _ in valid_pairs}:
        src_node = nodes_by_alias[s_alias]
        try:
            if src_node.get("is_local"):
                pubkeys_by_source[s_alias] = _ensure_local_pubkey()
            else:
                pubkeys_by_source[s_alias] = _ensure_remote_pubkey(src_node, hosts_by_alias, ssh_exec)
        except Exception as e:
            source_errors[s_alias] = str(e)

    # 2. Group keys by target and append to authorized_keys once per target
    keys_for_target = {}
    for s_alias, t_alias in valid_pairs:
        if s_alias in pubkeys_by_source:
            keys_for_target.setdefault(t_alias, []).append(pubkeys_by_source[s_alias])

    target_errors = {}
    for t_alias, klist in keys_for_target.items():
        try:
            _append_authorized_keys_on_target(hosts_by_alias[t_alias], klist, hosts_by_alias, ssh_exec)
        except Exception as e:
            target_errors[t_alias] = str(e)

    # 3. Sync managed Host <target> blocks into each source's ~/.ssh/config
    if sync_ssh_config:
        blocks_per_source = {}
        for s_alias, t_alias in valid_pairs:
            if s_alias in source_errors or t_alias in target_errors:
                continue
            src_node = nodes_by_alias[s_alias]
            tgt_node = hosts_by_alias[t_alias]
            connect_host, port, user, proxy_jump = resolve_target_for_source(src_node, tgt_node)
            blocks_per_source.setdefault(s_alias, {})[t_alias] = format_ssh_host_block(
                t_alias, connect_host, port=port, user=user, proxy_jump=proxy_jump
            )
        for s_alias, bmap in blocks_per_source.items():
            try:
                _sync_blocks_to_source_ssh_config(nodes_by_alias[s_alias], bmap, hosts_by_alias, ssh_exec)
            except Exception as e:
                source_errors[s_alias] = str(e)

    # 4. Re-probe affected sources to confirm live connectivity
    affected_sources = sorted({s for s, _ in valid_pairs if s not in source_errors})
    reprobe = probe_ssh_mesh(config_payload, ssh_exec, scope="all", source_filter=affected_sources) if affected_sources else {"matrix": {}}

    pair_results = []
    for s_alias, t_alias in valid_pairs:
        if s_alias in source_errors:
            pair_results.append({"source": s_alias, "target": t_alias, "ok": False, "error": source_errors[s_alias]})
        elif t_alias in target_errors:
            pair_results.append({"source": s_alias, "target": t_alias, "ok": False, "error": target_errors[t_alias]})
        else:
            cell = (reprobe.get("matrix") or {}).get(s_alias, {}).get(t_alias) or {"status": "unknown", "detail": ""}
            pair_results.append({
                "source": s_alias,
                "target": t_alias,
                "ok": cell.get("status") in ("alias_ok", "ip_ok"),
                "status": cell.get("status"),
                "detail": cell.get("detail"),
            })

    any_ok = any(r.get("ok") for r in pair_results)
    return {
        "ok": any_ok and not source_errors and not target_errors,
        "results": pair_results,
        "matrix_patch": reprobe.get("matrix", {}),
    }
