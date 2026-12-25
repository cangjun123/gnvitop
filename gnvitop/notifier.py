"""Server-side Webhook & ntfy push notification engine for gnvitop."""

import base64
from datetime import datetime
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from .prompt_builder import parse_iso_datetime


def _resolve_ntfy_endpoint(ntfy_server, ntfy_topic):
    """Normalize (server_url, topic) even if user pasted topic into server URL."""
    raw_server = str(ntfy_server or "https://ntfy.sh").strip().rstrip("/")
    raw_topic = str(ntfy_topic or "").strip().strip("/")
    if not raw_server.startswith(("http://", "https://")):
        raw_server = "https://" + raw_server

    parsed = urllib.parse.urlsplit(raw_server)
    path_parts = [p for p in parsed.path.split("/") if p]

    if not raw_topic and path_parts:
        raw_topic = path_parts[-1]
        base_path = "/" + "/".join(path_parts[:-1]) if len(path_parts) > 1 else ""
        base_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, base_path, "", ""))
        return base_url.rstrip("/") + "/", raw_topic

    if raw_topic and path_parts and path_parts[-1] == raw_topic:
        base_path = "/" + "/".join(path_parts[:-1]) if len(path_parts) > 1 else ""
        base_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, base_path, "", ""))
        return base_url.rstrip("/") + "/", raw_topic

    return raw_server + "/", raw_topic


def send_notification(
    webhook_config,
    title,
    message,
    event_type="manual",
    host="",
    priority=None,
    tags=None,
    timeout=12,
):
    """Send a push notification via ntfy (JSON publish) or generic Webhook.

    Returns (ok: bool, detail: str).
    """
    cfg = webhook_config or {}
    provider = str(cfg.get("provider") or "ntfy").strip()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if provider == "ntfy":
        endpoint_url, topic = _resolve_ntfy_endpoint(cfg.get("ntfy_server"), cfg.get("ntfy_topic"))
        if not topic:
            return False, "未填写 ntfy Topic 名称"

        prio = int(priority if priority is not None else (cfg.get("ntfy_priority") or 3))
        prio = min(max(prio, 1), 5)
        raw_tags = tags if tags is not None else cfg.get("ntfy_tags", "")
        if isinstance(raw_tags, str):
            tag_list = [t.strip() for t in raw_tags.split(",") if t.strip()]
        elif isinstance(raw_tags, (list, tuple)):
            tag_list = [str(t).strip() for t in raw_tags if str(t).strip()]
        else:
            tag_list = []

        # Publishing UTF-8 JSON to ntfy root avoids HTTP header latin-1 encoding errors with Chinese titles.
        body_obj = {
            "topic": topic,
            "title": str(title or "gnvitop 通知"),
            "message": str(message or ""),
            "priority": prio,
        }
        if tag_list:
            body_obj["tags"] = tag_list

        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "gnvitop-notifier/1.0",
        }
        auth_type = str(cfg.get("ntfy_auth_type") or "none").strip()
        if auth_type == "token" and cfg.get("ntfy_token"):
            headers["Authorization"] = f"Bearer {cfg['ntfy_token'].strip()}"
        elif auth_type == "basic" and cfg.get("ntfy_username"):
            raw_cred = f"{cfg['ntfy_username']}:{cfg.get('ntfy_password') or ''}".encode("utf-8")
            headers["Authorization"] = "Basic " + base64.b64encode(raw_cred).decode("ascii")

        data = json.dumps(body_obj, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(endpoint_url, data=data, headers=headers, method="POST")
    else:
        url = str(cfg.get("webhook_url") or "").strip()
        if not url:
            return False, "未填写 Webhook URL"
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "gnvitop-notifier/1.0",
        }
        custom_headers = cfg.get("webhook_headers")
        if isinstance(custom_headers, dict):
            for k, v in custom_headers.items():
                if k:
                    headers[str(k)] = str(v)

        tpl = str(cfg.get("webhook_template") or "").strip()
        if tpl:
            replacements = {
                "{{title}}": json.dumps(str(title or ""), ensure_ascii=False)[1:-1],
                "{{message}}": json.dumps(str(message or ""), ensure_ascii=False)[1:-1],
                "{{event}}": json.dumps(str(event_type or ""), ensure_ascii=False)[1:-1],
                "{{host}}": json.dumps(str(host or ""), ensure_ascii=False)[1:-1],
                "{{time}}": json.dumps(now_str, ensure_ascii=False)[1:-1],
            }
            rendered = tpl
            for k, v in replacements.items():
                rendered = rendered.replace(k, v)
            data = rendered.encode("utf-8")
        else:
            full_text = f"【{title}】\n{message}" if title else str(message)
            payload = {
                "title": str(title or "gnvitop 通知"),
                "message": str(message or ""),
                "text": full_text,
                "content": full_text,
                "event": event_type,
                "host": host,
                "timestamp": int(time.time()),
                "time": now_str,
            }
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            code = getattr(resp, "status", None) or resp.getcode()
            if 200 <= int(code) < 300:
                return True, f"发送成功 (HTTP {code})"
            return False, f"远端返回 HTTP {code}"
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            pass
        return False, f"HTTP {e.code}: {err_body or e.reason}"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


_EVENT_SEVERITY_MAP = {
    "host_offline": "critical",
    "gpu_hang": "warning",
    "disk_low": "warning",
    "gpu_overheat": "warning",
    "ephemeral_expiring": "warning",
    "host_recover": "success",
    "gpu_idle": "info",
    "agent": "info",
    "cli": "info",
    "manual": "info",
    "test": "info",
}


def severity_for_event(event_type, priority=3):
    """Map an alert/status event_type (and optional ntfy priority) to UI severity."""
    ev_key = str(event_type or "").strip()
    mapped = _EVENT_SEVERITY_MAP.get(ev_key)
    if mapped is not None:
        return mapped
    try:
        prio = int(priority if priority is not None else 3)
    except (TypeError, ValueError):
        prio = 3
    if prio >= 5:
        return "critical"
    if prio == 4:
        return "warning"
    return "info"


def _is_gpu_physically_free(gpu):
    util = gpu.get("gpu_utilization_pct")
    total_mb = gpu.get("memory_total_mb") or 0
    used_mb = gpu.get("memory_used_mb") or 0
    if util is not None and util < 0:
        # TPU: available when no active user Python processes
        return len(gpu.get("processes") or []) == 0
    util_ok = util is None or util < 10
    mem_ok = total_mb <= 0 or used_mb < total_mb * 0.1
    return util_ok and mem_ok


class NotificationMonitor:
    """Stateful background evaluator with streak confirmation & cooldown."""

    def __init__(self, sender=send_notification, event_recorder=None):
        self._lock = threading.Lock()
        self._sender = sender
        self._event_recorder = event_recorder
        self._cooldown_until = {}      # key -> epoch_ts
        self._offline_streaks = {}     # alias -> consecutive error count
        self._notified_offline = set() # aliases currently in alerted-offline state
        self._gpu_idle_streaks = {}    # (alias, idx) -> consecutive idle count
        self._gpu_was_busy = {}        # (alias, idx) -> bool (True once observed busy)
        self._disk_low_streaks = {}    # alias -> consecutive low-disk count
        self._overheat_streaks = {}    # (alias, idx) -> consecutive overheat count
        self._hang_since = {}          # (alias, idx) -> epoch_ts when >=1GB proc + 0% util began
        self._expiring_sent = set()    # (alias, expires_at, bucket)

    def set_event_recorder(self, recorder_fn):
        self._event_recorder = recorder_fn

    def reset(self):
        with self._lock:
            self._cooldown_until.clear()
            self._offline_streaks.clear()
            self._notified_offline.clear()
            self._gpu_idle_streaks.clear()
            self._gpu_was_busy.clear()
            self._disk_low_streaks.clear()
            self._overheat_streaks.clear()
            self._hang_since.clear()
            self._expiring_sent.clear()

    def _can_fire(self, key, now_ts, cooldown_secs):
        until = self._cooldown_until.get(key, 0)
        if now_ts < until:
            return False
        self._cooldown_until[key] = now_ts + cooldown_secs
        return True

    def evaluate(self, host_results, config_payload, now_ts=None):
        """Inspect fresh host telemetry and fire configured notifications."""
        wh = (config_payload or {}).get("webhook_config") or {}
        push_enabled = bool(wh.get("enabled"))
        recorder = self._event_recorder
        if not push_enabled and recorder is None:
            return []

        now = time.time() if now_ts is None else now_ts
        ev = wh.get("events") or {}
        confirm_n = max(1, int(wh.get("confirm_samples") or 2))
        cooldown_secs = max(0.0, float(wh.get("cooldown_minutes") if wh.get("cooldown_minutes") is not None else 30.0)) * 60.0

        cfg_hosts_by_alias = {
            h["alias"]: h for h in ((config_payload or {}).get("hosts") or []) if h.get("alias")
        }
        local_agent = (((config_payload or {}).get("agent_config") or {}).get("local_agent") or {})
        watched_set = set(ev.get("watched_hosts") or [])

        candidates = []  # list of (title, message, event_type, alias, priority, tags, should_push)

        with self._lock:
            for h in (host_results or []):
                alias = h.get("alias")
                status = h.get("status")
                if not alias or status == "connecting":
                    continue

                cfg_h = local_agent if h.get("is_local") else (cfg_hosts_by_alias.get(alias) or {})

                # 1. Host offline / recovery
                if status == "error":
                    streak = self._offline_streaks.get(alias, 0) + 1
                    self._offline_streaks[alias] = streak
                    want_offline_push = push_enabled and bool(ev.get("host_offline", True))
                    want_offline_record = recorder is not None
                    if (want_offline_push or want_offline_record) and streak >= confirm_n and alias not in self._notified_offline:
                        if self._can_fire(f"offline:{alias}", now, cooldown_secs):
                            self._notified_offline.add(alias)
                            err = h.get("error") or "连接失败"
                            candidates.append((
                                f"服务器离线告警 — {alias}",
                                f"主机 {alias} ({h.get('hostname') or alias}) 连续 {streak} 次探测失败：{err}",
                                "host_offline",
                                alias,
                                4,
                                "warning,rotating_light",
                                want_offline_push,
                            ))
                    continue
                else:
                    was_alerted_offline = alias in self._notified_offline
                    self._offline_streaks[alias] = 0
                    self._notified_offline.discard(alias)
                    want_recover_push = push_enabled and bool(ev.get("host_recover", True))
                    want_recover_record = recorder is not None
                    if was_alerted_offline and (want_recover_push or want_recover_record):
                        candidates.append((
                            f"服务器恢复在线 — {alias}",
                            f"主机 {alias} 已恢复正常连接。",
                            "host_recover",
                            alias,
                            3,
                            "white_check_mark",
                            want_recover_push,
                        ))

                # 2. GPU idle transition & overheat check
                allowed_gpus = cfg_h.get("allowed_gpus")
                watch_ok = (not ev.get("gpu_idle_watched_only")) or (alias in watched_set)
                newly_idle_gpus = []

                for gpu in (h.get("gpus") or []):
                    idx = gpu.get("index")
                    if idx is None:
                        continue
                    gkey = (alias, idx)
                    is_free = _is_gpu_physically_free(gpu)
                    if not is_free:
                        self._gpu_was_busy[gkey] = True
                        self._gpu_idle_streaks[gkey] = 0
                    else:
                        if self._gpu_was_busy.get(gkey) is None:
                            # Initial startup observation when already idle: baseline only, don't spam.
                            self._gpu_was_busy[gkey] = False
                            self._gpu_idle_streaks[gkey] = confirm_n
                        elif self._gpu_was_busy.get(gkey) is True:
                            idle_streak = self._gpu_idle_streaks.get(gkey, 0) + 1
                            self._gpu_idle_streaks[gkey] = idle_streak
                            if idle_streak >= confirm_n:
                                self._gpu_was_busy[gkey] = False
                                allowed_ok = (
                                    (not ev.get("gpu_idle_allowed_only", True))
                                    or (allowed_gpus is None)
                                    or (idx in allowed_gpus)
                                )
                                want_idle_push = push_enabled and bool(ev.get("gpu_idle", True)) and watch_ok and allowed_ok
                                want_idle_record = (recorder is not None) and allowed_ok
                                if want_idle_push or want_idle_record:
                                    if self._can_fire(f"gpu_idle:{alias}:{idx}", now, min(cooldown_secs, 300.0)):
                                        free_gb = max(0.0, (gpu.get("memory_free_mb") or 0) / 1024.0)
                                        newly_idle_gpus.append(f"GPU {idx} ({gpu.get('name')}, 空闲 {free_gb:.1f}GB)")

                    # Overheat check
                    temp_c = gpu.get("temperature_c")
                    overheat_threshold = float(ev.get("gpu_overheat_c") or 85.0)
                    want_overheat_push = push_enabled and bool(ev.get("gpu_overheat"))
                    want_overheat_record = recorder is not None
                    if (
                        (want_overheat_push or want_overheat_record)
                        and isinstance(temp_c, (int, float))
                        and not isinstance(temp_c, bool)
                        and temp_c >= overheat_threshold
                    ):
                        t_streak = self._overheat_streaks.get(gkey, 0) + 1
                        self._overheat_streaks[gkey] = t_streak
                        if t_streak >= confirm_n and self._can_fire(f"overheat:{alias}:{idx}", now, cooldown_secs):
                            candidates.append((
                                f"GPU 高温预警 — {alias}",
                                f"{alias} 的 GPU {idx} ({gpu.get('name')}) 当前温度达 {temp_c}°C！",
                                "gpu_overheat",
                                alias,
                                4,
                                "fire,warning",
                                want_overheat_push,
                            ))
                    else:
                        self._overheat_streaks[gkey] = 0

                    # Suspected training hang check (process holding >=1GB VRAM with 0% GPU util for >= gpu_hang_minutes)
                    procs = gpu.get("processes") or []
                    used_mb = gpu.get("memory_used_mb") or 0
                    util_pct = gpu.get("gpu_utilization_pct")
                    is_stalled_busy = bool(procs) and used_mb >= 1024 and (util_pct is not None and 0 <= util_pct <= 1)
                    if is_stalled_busy:
                        started = self._hang_since.setdefault(gkey, now)
                        stalled_secs = max(int(gpu.get("stalled_seconds") or 0), int(now - started))
                        hang_mins = float(ev.get("gpu_hang_minutes") if ev.get("gpu_hang_minutes") is not None else 20.0)
                        want_hang_push = push_enabled and bool(ev.get("gpu_hang", True))
                        want_hang_record = recorder is not None
                        if (want_hang_push or want_hang_record) and stalled_secs >= hang_mins * 60:
                            if self._can_fire(f"gpu_hang:{alias}:{idx}", now, cooldown_secs):
                                proc_desc = "；".join(
                                    f"{p.get('user', '?')}(PID {p.get('pid')}: {(p.get('command') or 'python')[:70]})"
                                    for p in procs[:3]
                                )
                                candidates.append((
                                    f"训练疑似卡死预警 — {alias}",
                                    f"{alias} 的 GPU {idx} ({gpu.get('name')}) 显存占用 {used_mb / 1024:.1f} GB，"
                                    f"但 GPU 利用率已连续 {stalled_secs // 60} 分钟为 0%！\n涉及进程：{proc_desc}",
                                    "gpu_hang",
                                    alias,
                                    4,
                                    "warning,hourglass",
                                    want_hang_push,
                                ))
                    else:
                        self._hang_since.pop(gkey, None)

                if newly_idle_gpus:
                    should_push_idle = push_enabled and bool(ev.get("gpu_idle", True)) and watch_ok
                    candidates.append((
                        f"GPU 空闲释放 — {alias}",
                        f"主机 {alias} 释放了 {len(newly_idle_gpus)} 张可用显卡：\n" + "\n".join(f"• {item}" for item in newly_idle_gpus),
                        "gpu_idle",
                        alias,
                        3,
                        "tada,computer",
                        should_push_idle,
                    ))

                # 3. Disk low warning
                disk = (h.get("system") or {}).get("disk")
                want_disk_push = push_enabled and bool(ev.get("disk_low", True))
                want_disk_record = recorder is not None
                if (want_disk_push or want_disk_record) and isinstance(disk, dict) and disk.get("total_bytes"):
                    free_gb = (disk.get("free_bytes") or 0) / (1024 ** 3)
                    threshold_gb = float(ev.get("disk_low_gb") or 20.0)
                    if free_gb < threshold_gb:
                        d_streak = self._disk_low_streaks.get(alias, 0) + 1
                        self._disk_low_streaks[alias] = d_streak
                        if d_streak >= confirm_n and self._can_fire(f"disk_low:{alias}", now, cooldown_secs):
                            mount = disk.get("path") or disk.get("mount") or "~"
                            candidates.append((
                                f"磁盘空间不足 — {alias}",
                                f"主机 {alias} 路径 {mount} 剩余空间仅 {free_gb:.1f} GB（低于阈值 {threshold_gb:.0f} GB），请及时清理避免保存权重失败。",
                                "disk_low",
                                alias,
                                4,
                                "floppy_disk,warning",
                                want_disk_push,
                            ))
                    else:
                        self._disk_low_streaks[alias] = 0

                # 4. Ephemeral host expiry warning
                expires_at = cfg_h.get("expires_at") or h.get("expires_at")
                want_eph_push = push_enabled and bool(ev.get("ephemeral_expiring", True))
                want_eph_record = recorder is not None
                if (want_eph_push or want_eph_record) and (cfg_h.get("is_ephemeral") or expires_at):
                    exp_ts = parse_iso_datetime(expires_at)
                    if exp_ts is not None:
                        rem_h = (exp_ts - now) / 3600.0
                        warn_h = float(ev.get("ephemeral_warn_hours") or 2.0)
                        bucket = None
                        if 0 < rem_h <= min(0.5, warn_h):
                            bucket = "30m"
                        elif 0 < rem_h <= warn_h:
                            bucket = "warn"
                        if bucket and (alias, expires_at, bucket) not in self._expiring_sent:
                            self._expiring_sent.add((alias, expires_at, bucket))
                            dt_str = datetime.fromtimestamp(exp_ts).strftime("%Y-%m-%d %H:%M")
                            candidates.append((
                                f"临时服务器即将到期 — {alias}",
                                f"临时租用主机 {alias} 将于 {dt_str} 到期（剩余约 {rem_h * 60:.0f} 分钟），请尽快上传训练权重并回收日志！",
                                "ephemeral_expiring",
                                alias,
                                4 if bucket == "30m" else 3,
                                "hourglass_flowing_sand,warning",
                                want_eph_push,
                            ))

        sent_events = []
        records_to_store = []
        for title, message, event_type, alias, prio, tags, should_push in candidates:
            pushed_ok = False
            if should_push:
                ok, detail = self._sender(
                    wh, title=title, message=message, event_type=event_type, host=alias, priority=prio, tags=tags
                )
                pushed_ok = bool(ok)
                sent_events.append({"event": event_type, "host": alias, "ok": ok, "detail": detail})
            if recorder is not None:
                records_to_store.append({
                    "timestamp": now,
                    "event_type": event_type,
                    "alias": alias,
                    "severity": severity_for_event(event_type, prio),
                    "title": title,
                    "message": message,
                    "pushed": 1 if pushed_ok else 0,
                })

        if recorder is not None and records_to_store:
            try:
                recorder(records_to_store)
            except Exception:
                pass

        return sent_events


notification_monitor = NotificationMonitor()
