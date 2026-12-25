"""Indexed dashboard history with a one-time import of legacy JSONL samples."""

from contextlib import closing
import json
import math
import os
import sqlite3
import threading
import time


def _finite_nonneg(val):
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) and num >= 0.0 else None


def _extract_sample_metrics(item):
    """Extract normalized host-level metrics from a current or legacy sample dict."""
    status = item.get("status")
    is_online = status in (None, "", "ok", "no_gpu")

    gpu_keys = set()
    for map_field in (
        "gpu_utils_pct",
        "gpu_mem_used_mb",
        "gpu_mem_total_mb",
        "gpu_power_w",
        "gpu_temperatures_c",
    ):
        mapping = item.get(map_field)
        if isinstance(mapping, dict):
            for k in mapping:
                ks = str(k)
                if ks.isdigit():
                    gpu_keys.add(ks)

    raw_gc = _finite_nonneg(item.get("gpu_count"))
    gpu_count = max(int(raw_gc or 0), len(gpu_keys)) if is_online else 0

    # 1. GPU utilization (%)
    util_pct = None
    utils_map = item.get("gpu_utils_pct")
    if isinstance(utils_map, dict):
        u_vals = [v for v in (_finite_nonneg(raw) for raw in utils_map.values()) if v is not None]
        if u_vals:
            util_pct = sum(u_vals) / len(u_vals)
    if util_pct is None:
        util_pct = _finite_nonneg(item.get("gpu_util_avg"))

    # 2. VRAM used & total (GB)
    mem_used_mb = None
    used_map = item.get("gpu_mem_used_mb")
    if isinstance(used_map, dict):
        m_vals = [v for v in (_finite_nonneg(raw) for raw in used_map.values()) if v is not None]
        if m_vals:
            mem_used_mb = sum(m_vals)

    mem_total_mb = None
    tot_map = item.get("gpu_mem_total_mb")
    if isinstance(tot_map, dict):
        t_vals = [v for v in (_finite_nonneg(raw) for raw in tot_map.values()) if v is not None and v > 0.0]
        if t_vals:
            mem_total_mb = sum(t_vals)

    free_mb = _finite_nonneg(item.get("gpu_memory_free_mb"))
    free_pct = _finite_nonneg(item.get("gpu_memory_free_pct"))
    if mem_total_mb is None:
        inferred_from_pct = (free_mb / (free_pct / 100.0)) if (
            free_mb is not None and free_pct is not None and 0.0 < free_pct <= 100.0
        ) else None
        if mem_used_mb is not None and free_mb is not None:
            sum_mb = mem_used_mb + free_mb
            mem_total_mb = max(sum_mb, inferred_from_pct) if inferred_from_pct is not None else sum_mb
        elif inferred_from_pct is not None:
            mem_total_mb = inferred_from_pct
            if mem_used_mb is None:
                mem_used_mb = max(0.0, inferred_from_pct - free_mb)

    mem_used_gb = (mem_used_mb / 1024.0) if (is_online and mem_used_mb is not None) else None
    mem_total_gb = (mem_total_mb / 1024.0) if (is_online and mem_total_mb is not None and mem_total_mb > 0.0) else None

    # 3. GPU power draw (W)
    power_w = _finite_nonneg(item.get("gpu_power_total_w"))
    if power_w is None:
        pwr_map = item.get("gpu_power_w")
        if isinstance(pwr_map, dict):
            p_vals = [v for v in (_finite_nonneg(raw) for raw in pwr_map.values()) if v is not None]
            if p_vals:
                power_w = sum(p_vals)

    # 4. Peak GPU temperature (°C)
    temp_max_c = None
    temp_map = item.get("gpu_temperatures_c")
    if isinstance(temp_map, dict):
        t_vals = [v for v in (_finite_nonneg(raw) for raw in temp_map.values()) if v is not None]
        if t_vals:
            temp_max_c = max(t_vals)
    if temp_max_c is None:
        temp_max_c = _finite_nonneg(item.get("gpu_temp_max_c"))
        if temp_max_c is None:
            temp_max_c = _finite_nonneg(item.get("gpu_temp_avg_c"))

    if not is_online:
        util_pct = None
        power_w = None
        temp_max_c = None

    return {
        "is_online": is_online,
        "gpu_count": gpu_count,
        "util_pct": util_pct,
        "mem_used_gb": mem_used_gb,
        "mem_total_gb": mem_total_gb,
        "power_w": power_w,
        "temp_max_c": temp_max_c,
    }


def _merge_session_intervals(intervals, max_gap=60.0, min_duration=30.0):
    """Merge sorted/unsorted [start, end] intervals within max_gap, enforcing min_duration per segment."""
    if not intervals:
        return [], 0.0
    ordered = sorted(intervals, key=lambda pair: (pair[0], pair[1]))
    merged = []
    total_secs = 0.0
    cur_start, cur_end = ordered[0]
    for s, e in ordered[1:]:
        if s <= cur_end + max_gap:
            if e > cur_end:
                cur_end = e
        else:
            dur = max(min_duration, cur_end - cur_start)
            total_secs += dur
            merged.append((cur_start, cur_start + dur))
            cur_start, cur_end = s, e
    dur = max(min_duration, cur_end - cur_start)
    total_secs += dur
    merged.append((cur_start, cur_start + dur))
    return merged, total_secs


def _union_intervals_duration(intervals):
    """Compute physical union duration of already-normalized [start, end] segments without gap bridging."""
    if not intervals:
        return 0.0
    ordered = sorted(intervals, key=lambda pair: (pair[0], pair[1]))
    total = 0.0
    cur_start, cur_end = ordered[0]
    for s, e in ordered[1:]:
        if s <= cur_end:
            if e > cur_end:
                cur_end = e
        else:
            total += max(0.0, cur_end - cur_start)
            cur_start, cur_end = s, e
    total += max(0.0, cur_end - cur_start)
    return total


class HistoryStore:
    SESSION_MERGE_GAP_SECONDS = 300.0

    def __init__(self, legacy_path, retention_seconds, prune_interval):
        self.legacy_path = os.fspath(legacy_path)
        self.path = os.path.splitext(self.legacy_path)[0] + ".sqlite3"
        self.retention_seconds = retention_seconds
        self.prune_interval = prune_interval
        self._ready = False
        self._init_lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._last_prune = 0

    def _connect(self):
        return sqlite3.connect(self.path, timeout=60)

    def prepare(self):
        """Import once, atomically, leaving the original history file untouched."""
        if self._ready:
            return
        with self._init_lock:
            if self._ready:
                return
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            with closing(self._connect()) as conn, conn:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("""CREATE TABLE IF NOT EXISTS samples (
                    id INTEGER PRIMARY KEY,
                    alias TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    data TEXT NOT NULL
                )""")
                conn.execute("CREATE INDEX IF NOT EXISTS samples_host_time ON samples(alias, timestamp)")
                conn.execute("CREATE INDEX IF NOT EXISTS samples_time ON samples(timestamp)")
                conn.execute("""CREATE TABLE IF NOT EXISTS process_sessions (
                    id INTEGER PRIMARY KEY,
                    alias TEXT NOT NULL,
                    gpu_index INTEGER NOT NULL,
                    pid INTEGER NOT NULL,
                    user TEXT NOT NULL,
                    command TEXT NOT NULL,
                    first_seen REAL NOT NULL,
                    last_seen REAL NOT NULL,
                    peak_mem_mb REAL NOT NULL,
                    last_mem_mb REAL NOT NULL
                )""")
                conn.execute("CREATE INDEX IF NOT EXISTS ps_host_last ON process_sessions(alias, last_seen)")
                conn.execute("CREATE INDEX IF NOT EXISTS ps_last_seen ON process_sessions(last_seen)")
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS ps_lookup ON process_sessions(alias, gpu_index, pid, user, last_seen)"
                )
                conn.execute("""CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY,
                    timestamp REAL NOT NULL,
                    event_type TEXT NOT NULL,
                    alias TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    pushed INTEGER NOT NULL DEFAULT 0
                )""")
                conn.execute("CREATE INDEX IF NOT EXISTS events_time ON events(timestamp DESC, id DESC)")
                conn.execute("CREATE INDEX IF NOT EXISTS events_host_time ON events(alias, timestamp DESC, id DESC)")
                conn.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)")
                conn.execute("BEGIN IMMEDIATE")
                imported = conn.execute("SELECT value FROM metadata WHERE key = 'legacy_imported'").fetchone()
                if not imported:
                    self._import_legacy(conn)
                    conn.execute("INSERT INTO metadata VALUES ('legacy_imported', '1')")
            self._ready = True

    def _import_legacy(self, conn):
        cutoff = time.time() - self.retention_seconds
        try:
            source = open(self.legacy_path, "r", encoding="utf-8")
        except FileNotFoundError:
            return
        with source:
            batch = []
            for line in source:
                try:
                    item = json.loads(line)
                    if not isinstance(item, dict):
                        continue
                    alias = item.get("alias")
                    timestamp = float(item.get("timestamp"))
                except (ValueError, TypeError):
                    continue
                if not isinstance(alias, str) or not alias or not math.isfinite(timestamp) or timestamp < cutoff:
                    continue
                item["timestamp"] = timestamp
                batch.append((alias, timestamp, json.dumps(item, separators=(",", ":"))))
                if len(batch) >= 1000:
                    conn.executemany("INSERT INTO samples(alias, timestamp, data) VALUES (?, ?, ?)", batch)
                    batch.clear()
            conn.executemany("INSERT INTO samples(alias, timestamp, data) VALUES (?, ?, ?)", batch)

    def _upsert_sessions(self, conn, sessions_batch):
        for item in sessions_batch:
            alias = item.get("alias")
            if not alias:
                continue
            gpu_idx = int(item.get("gpu_index") or 0)
            pid = int(item.get("pid") or 0)
            user = str(item.get("user") or "unknown")
            cmd = str(item.get("command") or "")[:300]
            ts = float(item["timestamp"])
            mem_mb = float(item.get("mem_mb") or 0.0)
            elapsed_s = item.get("elapsed_seconds")

            existing = conn.execute(
                """SELECT id, command, first_seen, last_seen, peak_mem_mb
                   FROM process_sessions
                   WHERE alias = ? AND gpu_index = ? AND pid = ? AND user = ?
                   ORDER BY last_seen DESC, id DESC LIMIT 1""",
                (alias, gpu_idx, pid, user),
            ).fetchone()

            merged = False
            if existing is not None:
                row_id, prev_cmd, first_seen, last_seen, peak_mem = existing
                gap = ts - last_seen
                # Detect PID reuse if ps elapsed_seconds proves the process started well after first_seen
                pid_reused = (
                    isinstance(elapsed_s, (int, float))
                    and elapsed_s >= 0
                    and (ts - float(elapsed_s)) > (first_seen + 90.0)
                )
                # Also split if both commands are non-empty and clearly represent a different command
                cmd_changed = bool(prev_cmd and cmd and prev_cmd[:40] != cmd[:40])
                if -5.0 <= gap <= self.SESSION_MERGE_GAP_SECONDS and not pid_reused and not cmd_changed:
                    best_cmd = cmd if len(cmd) >= len(prev_cmd or "") else prev_cmd
                    conn.execute(
                        """UPDATE process_sessions
                           SET last_seen = ?, peak_mem_mb = ?, last_mem_mb = ?, command = ?
                           WHERE id = ?""",
                        (max(last_seen, ts), max(peak_mem, mem_mb), mem_mb, best_cmd, row_id),
                    )
                    merged = True

            if not merged:
                if isinstance(elapsed_s, (int, float)) and elapsed_s > 0:
                    inferred_first = max(ts - self.retention_seconds, ts - float(elapsed_s))
                else:
                    inferred_first = ts
                conn.execute(
                    """INSERT INTO process_sessions(
                           alias, gpu_index, pid, user, command, first_seen, last_seen, peak_mem_mb, last_mem_mb
                       ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (alias, gpu_idx, pid, user, cmd, round(inferred_first, 3), round(ts, 3), mem_mb, mem_mb),
                )

    def record(self, samples, now, sessions_batch=None):
        self.prepare()
        rows = [(s["alias"], s["timestamp"], json.dumps(s, separators=(",", ":"))) for s in samples]
        with self._write_lock:
            prune = now - self._last_prune > self.prune_interval
            with closing(self._connect()) as conn, conn:
                conn.executemany("INSERT INTO samples(alias, timestamp, data) VALUES (?, ?, ?)", rows)
                if sessions_batch:
                    self._upsert_sessions(conn, sessions_batch)
                if prune:
                    cutoff = now - self.retention_seconds
                    conn.execute("DELETE FROM samples WHERE timestamp < ?", (cutoff,))
                    conn.execute("DELETE FROM process_sessions WHERE last_seen < ?", (cutoff,))
                    conn.execute("DELETE FROM events WHERE timestamp < ?", (cutoff,))
            if prune:
                self._last_prune = now

    def load_sessions(self, alias, cutoff, max_sessions=400):
        self.prepare()
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(
                """SELECT gpu_index, pid, user, command, first_seen, last_seen, peak_mem_mb, last_mem_mb
                   FROM process_sessions
                   WHERE alias = ? AND last_seen >= ?
                   ORDER BY last_seen DESC, first_seen DESC, id DESC
                   LIMIT ?""",
                (alias, cutoff, int(max_sessions)),
            ).fetchall()
        return [
            {
                "gpu_index": r[0],
                "pid": r[1],
                "user": r[2],
                "command": r[3],
                "first_seen": round(r[4], 3),
                "last_seen": round(r[5], 3),
                "peak_mem_mb": round(r[6], 1),
                "last_mem_mb": round(r[7], 1),
            }
            for r in rows
        ]

    def load(self, alias, cutoff, max_points):
        self.prepare()
        with closing(self._connect()) as conn, conn:
            # Keep IDs and their payloads in the same snapshot even during pruning.
            conn.execute("BEGIN")
            ids = [row[0] for row in conn.execute(
                "SELECT id FROM samples WHERE alias = ? AND timestamp >= ? ORDER BY timestamp, id",
                (alias, cutoff),
            )]
            if len(ids) > max_points:
                # Select from the covering index before reading/parsing JSON.
                # Include both endpoints and keep the response strictly bounded.
                ids = [ids[i * (len(ids) - 1) // (max_points - 1)] for i in range(max_points)]
            payloads = {}
            for start in range(0, len(ids), 500):
                batch = ids[start:start + 500]
                placeholders = ",".join("?" for _ in batch)
                payloads.update(conn.execute(
                    "SELECT id, data FROM samples WHERE id IN (" + placeholders + ")", batch,
                ))
            return [json.loads(payloads[row_id]) for row_id in ids]

    def record_events(self, events, now=None):
        self.prepare()
        if not events:
            return 0
        if isinstance(events, dict):
            events = [events]
        default_ts = time.time() if now is None else float(now)
        rows = []
        for ev in events:
            if not isinstance(ev, dict):
                continue
            raw_ts = ev.get("timestamp")
            try:
                ts = default_ts if raw_ts is None else float(raw_ts)
            except (TypeError, ValueError):
                ts = default_ts
            if not math.isfinite(ts):
                ts = default_ts
            event_type = str(ev.get("event_type") or "info").strip() or "info"
            raw_alias = ev.get("alias")
            if raw_alias is None:
                raw_alias = ev.get("host") or ""
            alias = str(raw_alias).strip()
            severity = str(ev.get("severity") or "info").strip() or "info"
            title = str(ev.get("title") or "").strip()
            message = str(ev.get("message") or "").strip()
            raw_pushed = ev.get("pushed", 0)
            pushed = 0 if raw_pushed in (0, False, None, "", "0", "false", "False") else 1
            rows.append((ts, event_type, alias, severity, title, message, pushed))
        if not rows:
            return 0
        with self._write_lock:
            with closing(self._connect()) as conn, conn:
                conn.executemany(
                    """INSERT INTO events(
                           timestamp, event_type, alias, severity, title, message, pushed
                       ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    rows,
                )
        return len(rows)

    def load_events(self, cutoff=0, alias=None, event_type=None, limit=200):
        self.prepare()
        sql = "SELECT id, timestamp, event_type, alias, severity, title, message, pushed FROM events WHERE timestamp >= ?"
        params = [float(cutoff or 0)]
        if alias is not None:
            alias_str = str(alias).strip()
            if alias_str:
                sql += " AND alias = ?"
                params.append(alias_str)
        if event_type is not None:
            if isinstance(event_type, (list, tuple, set)):
                types = [str(t).strip() for t in event_type if str(t).strip()]
            else:
                types = [t.strip() for t in str(event_type).split(",") if t.strip()]
            if len(types) == 1:
                sql += " AND event_type = ?"
                params.append(types[0])
            elif len(types) > 1:
                placeholders = ",".join("?" for _ in types)
                sql += f" AND event_type IN ({placeholders})"
                params.extend(types)
        max_rows = max(1, int(limit or 200))
        sql += " ORDER BY timestamp DESC, id DESC LIMIT ?"
        params.append(max_rows)
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            {
                "id": r[0],
                "timestamp": r[1],
                "event_type": r[2],
                "alias": r[3],
                "severity": r[4],
                "title": r[5],
                "message": r[6],
                "pushed": bool(r[7]),
            }
            for r in rows
        ]

    def clear_events(self, alias=None):
        self.prepare()
        alias_str = str(alias).strip() if alias is not None else ""
        with self._write_lock:
            with closing(self._connect()) as conn, conn:
                if alias_str:
                    cur = conn.execute("DELETE FROM events WHERE alias = ?", (alias_str,))
                else:
                    cur = conn.execute("DELETE FROM events")
                return int(cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else 0)

    def load_cluster_summary(self, cutoff, now=None, max_buckets=180):
        self.prepare()
        cutoff_ts = float(cutoff)
        now_ts = time.time() if now is None else float(now)
        if now_ts < cutoff_ts:
            now_ts = cutoff_ts
        span = max(60.0, now_ts - cutoff_ts)
        bucket_secs = int(max(30, math.ceil(span / max(10, int(max_buckets or 180)))))

        host_stats = {}
        # bucket_idx -> alias -> accumulator of raw samples in that (bucket_idx, alias)
        bucket_host_acc = {}

        def _ensure_host(h_alias):
            st = host_stats.get(h_alias)
            if st is None:
                st = {
                    "sample_count": 0,
                    "ok_count": 0,
                    "max_gpu_count": 0,
                    "util_sum": 0.0,
                    "util_cnt": 0,
                    "peak_util_pct": None,
                    "mem_used_gb_sum": 0.0,
                    "mem_used_gb_cnt": 0,
                    "peak_mem_used_gb": None,
                    "max_mem_total_gb": None,
                    "power_sum": 0.0,
                    "power_cnt": 0,
                    "peak_power_w": None,
                    "peak_temp_c": None,
                }
                host_stats[h_alias] = st
            return st

        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN")
            session_rows = conn.execute(
                """SELECT alias, gpu_index, pid, user, first_seen, last_seen, peak_mem_mb
                   FROM process_sessions
                   WHERE last_seen >= ?""",
                (cutoff_ts,),
            ).fetchall()
            sample_cursor = conn.execute(
                "SELECT alias, timestamp, data FROM samples WHERE timestamp >= ? AND timestamp <= ? ORDER BY timestamp",
                (cutoff_ts, now_ts),
            )
            for alias, ts, raw_data in sample_cursor:
                if not alias:
                    continue
                try:
                    item = json.loads(raw_data)
                except (TypeError, ValueError):
                    continue
                if not isinstance(item, dict):
                    continue

                m = _extract_sample_metrics(item)
                st = _ensure_host(alias)
                st["sample_count"] += 1
                if m["is_online"]:
                    st["ok_count"] += 1
                if m["gpu_count"] > st["max_gpu_count"]:
                    st["max_gpu_count"] = m["gpu_count"]
                if m["util_pct"] is not None:
                    st["peak_util_pct"] = m["util_pct"] if st["peak_util_pct"] is None else max(st["peak_util_pct"], m["util_pct"])
                if m["mem_used_gb"] is not None:
                    st["peak_mem_used_gb"] = (
                        m["mem_used_gb"] if st["peak_mem_used_gb"] is None else max(st["peak_mem_used_gb"], m["mem_used_gb"])
                    )
                if m["mem_total_gb"] is not None:
                    st["max_mem_total_gb"] = (
                        m["mem_total_gb"] if st["max_mem_total_gb"] is None else max(st["max_mem_total_gb"], m["mem_total_gb"])
                    )
                if m["power_w"] is not None:
                    st["peak_power_w"] = m["power_w"] if st["peak_power_w"] is None else max(st["peak_power_w"], m["power_w"])
                if m["temp_max_c"] is not None:
                    st["peak_temp_c"] = m["temp_max_c"] if st["peak_temp_c"] is None else max(st["peak_temp_c"], m["temp_max_c"])

                b_idx = max(0, int((float(ts) - cutoff_ts) // bucket_secs))
                by_alias = bucket_host_acc.setdefault(b_idx, {})
                acc = by_alias.get(alias)
                if acc is None:
                    acc = {
                        "is_online": m["is_online"],
                        "gpu_count": m["gpu_count"],
                        "util_sum": 0.0,
                        "util_cnt": 0,
                        "mem_used_sum": 0.0,
                        "mem_used_cnt": 0,
                        "mem_total_max": None,
                        "power_sum": 0.0,
                        "power_cnt": 0,
                    }
                    by_alias[alias] = acc
                else:
                    acc["is_online"] = acc["is_online"] or m["is_online"]
                    if m["gpu_count"] > acc["gpu_count"]:
                        acc["gpu_count"] = m["gpu_count"]

                if m["util_pct"] is not None:
                    acc["util_sum"] += m["util_pct"]
                    acc["util_cnt"] += 1
                if m["mem_used_gb"] is not None:
                    acc["mem_used_sum"] += m["mem_used_gb"]
                    acc["mem_used_cnt"] += 1
                if m["mem_total_gb"] is not None:
                    acc["mem_total_max"] = (
                        m["mem_total_gb"] if acc["mem_total_max"] is None else max(acc["mem_total_max"], m["mem_total_gb"])
                    )
                if m["power_w"] is not None:
                    acc["power_sum"] += m["power_w"]
                    acc["power_cnt"] += 1

        buckets_list = []
        for b_idx in sorted(bucket_host_acc.keys()):
            by_alias = bucket_host_acc[b_idx]
            b_ts = min(now_ts, cutoff_ts + b_idx * bucket_secs)
            total_hosts = len(by_alias)
            online_hosts = 0
            online_gpus = 0
            util_weighted_sum = 0.0
            util_weight_total = 0.0
            mem_used_total = 0.0
            has_mem_used = False
            mem_cap_total = 0.0
            has_mem_cap = False
            power_total = 0.0
            has_power = False

            for alias, acc in by_alias.items():
                st = host_stats[alias]
                h_util = (acc["util_sum"] / acc["util_cnt"]) if acc["util_cnt"] > 0 else None
                h_mem_used = (acc["mem_used_sum"] / acc["mem_used_cnt"]) if acc["mem_used_cnt"] > 0 else None
                h_mem_total = acc["mem_total_max"]
                h_power = (acc["power_sum"] / acc["power_cnt"]) if acc["power_cnt"] > 0 else None

                if h_util is not None:
                    st["util_sum"] += h_util
                    st["util_cnt"] += 1
                if h_mem_used is not None:
                    st["mem_used_gb_sum"] += h_mem_used
                    st["mem_used_gb_cnt"] += 1
                if h_power is not None:
                    st["power_sum"] += h_power
                    st["power_cnt"] += 1

                if not acc["is_online"]:
                    continue
                online_hosts += 1
                online_gpus += acc["gpu_count"]
                if h_util is not None:
                    w = float(acc["gpu_count"]) if acc["gpu_count"] > 0 else 1.0
                    util_weighted_sum += h_util * w
                    util_weight_total += w
                if h_mem_used is not None:
                    mem_used_total += h_mem_used
                    has_mem_used = True
                if h_mem_total is not None:
                    mem_cap_total += h_mem_total
                    has_mem_cap = True
                if h_power is not None:
                    power_total += h_power
                    has_power = True

            buckets_list.append({
                "timestamp": round(b_ts, 3),
                "online_hosts": online_hosts,
                "total_hosts": total_hosts,
                "online_gpus": online_gpus,
                "cluster_util_pct": round(util_weighted_sum / util_weight_total, 1) if util_weight_total > 0 else None,
                "total_mem_used_gb": round(mem_used_total, 2) if has_mem_used else None,
                "total_mem_total_gb": round(mem_cap_total, 2) if has_mem_cap else None,
                "total_power_w": round(power_total, 1) if has_power else None,
            })

        # Integrate cluster power draw across buckets (trapezoidal across <= 4*bucket_secs gaps, with half-bucket run caps)
        power_pts = [(b["timestamp"], b["total_power_w"]) for b in buckets_list if b["total_power_w"] is not None]
        estimated_kwh = None
        if power_pts:
            max_bridge_gap = float(bucket_secs) * 4.0
            half_bucket = float(bucket_secs) * 0.5
            watt_seconds = 0.0
            n_pts = len(power_pts)
            for idx, (pts_ts, pts_w) in enumerate(power_pts):
                if idx == 0:
                    watt_seconds += pts_w * half_bucket
                else:
                    prev_ts, prev_w = power_pts[idx - 1]
                    dt = pts_ts - prev_ts
                    if 0.0 < dt <= max_bridge_gap:
                        watt_seconds += 0.5 * (prev_w + pts_w) * dt
                    else:
                        watt_seconds += prev_w * half_bucket + pts_w * half_bucket
                if idx == n_pts - 1:
                    watt_seconds += pts_w * half_bucket
            estimated_kwh = round((watt_seconds / 3600.0) / 1000.0, 2)

        # Process sessions: deduplicated GPU-hours per (user, alias, gpu_index)
        intervals_by_uhg = {}
        user_session_counts = {}
        user_peak_mem = {}
        total_sessions_count = 0

        for alias, gpu_idx, _pid, user, first_seen, last_seen, peak_mem_mb in session_rows:
            if not alias:
                continue
            fs = float(first_seen or 0.0)
            ls = max(fs, float(last_seen or fs))
            if ls < cutoff_ts or fs > now_ts:
                continue
            a = max(cutoff_ts, fs)
            b = min(now_ts, ls)
            if fs < ls and b <= a:
                continue
            u = str(user or "unknown")
            g_idx = int(gpu_idx or 0)
            _ensure_host(alias)
            if (g_idx + 1) > host_stats[alias]["max_gpu_count"]:
                host_stats[alias]["max_gpu_count"] = g_idx + 1
            total_sessions_count += 1
            user_session_counts[u] = user_session_counts.get(u, 0) + 1
            pm = float(peak_mem_mb or 0.0)
            if pm > user_peak_mem.get(u, 0.0):
                user_peak_mem[u] = pm
            intervals_by_uhg.setdefault((u, alias, g_idx), []).append((a, b))

        user_total_secs = {}
        user_host_secs = {}
        host_gpu_segments = {}

        for (u, alias, g_idx), ivals in intervals_by_uhg.items():
            merged_segs, dur_secs = _merge_session_intervals(ivals, max_gap=60.0, min_duration=30.0)
            user_total_secs[u] = user_total_secs.get(u, 0.0) + dur_secs
            uh_map = user_host_secs.setdefault(u, {})
            uh_map[alias] = uh_map.get(alias, 0.0) + dur_secs
            host_gpu_segments.setdefault((alias, g_idx), []).extend(merged_segs)

        occupied_secs_by_host = {}
        for (alias, _g_idx), segs in host_gpu_segments.items():
            occupied_secs_by_host[alias] = occupied_secs_by_host.get(alias, 0.0) + _union_intervals_duration(segs)

        grand_total_gpu_secs = sum(user_total_secs.values())
        total_gpu_hours = grand_total_gpu_secs / 3600.0

        users_list = []
        for u, secs in sorted(
            user_total_secs.items(),
            key=lambda kv: (-kv[1], -user_session_counts.get(kv[0], 0), kv[0]),
        ):
            hrs = secs / 3600.0
            pct = (secs / grand_total_gpu_secs * 100.0) if grand_total_gpu_secs > 0.0 else 0.0
            top_hosts = [
                {"alias": h_alias, "gpu_hours": round(h_secs / 3600.0, 2)}
                for h_alias, h_secs in sorted(
                    user_host_secs.get(u, {}).items(),
                    key=lambda kv: (-kv[1], kv[0]),
                )[:5]
            ]
            users_list.append({
                "user": u,
                "gpu_hours": round(hrs, 2),
                "share_pct": round(pct, 1),
                "session_count": user_session_counts.get(u, 0),
                "peak_mem_mb": round(user_peak_mem.get(u, 0.0), 1),
                "top_hosts": top_hosts,
            })

        hosts_list = []
        for alias, st in host_stats.items():
            avg_util = round(st["util_sum"] / st["util_cnt"], 1) if st["util_cnt"] > 0 else None
            hosts_list.append({
                "alias": alias,
                "sample_count": st["sample_count"],
                "ok_count": st["ok_count"],
                "online_pct": round(st["ok_count"] / st["sample_count"] * 100.0, 1) if st["sample_count"] > 0 else 0.0,
                "max_gpu_count": st["max_gpu_count"],
                "avg_util_pct": avg_util,
                "peak_util_pct": round(st["peak_util_pct"], 1) if st["peak_util_pct"] is not None else None,
                "avg_mem_used_gb": (
                    round(st["mem_used_gb_sum"] / st["mem_used_gb_cnt"], 2) if st["mem_used_gb_cnt"] > 0 else None
                ),
                "peak_mem_used_gb": round(st["peak_mem_used_gb"], 2) if st["peak_mem_used_gb"] is not None else None,
                "max_mem_total_gb": round(st["max_mem_total_gb"], 2) if st["max_mem_total_gb"] is not None else None,
                "avg_power_w": round(st["power_sum"] / st["power_cnt"], 1) if st["power_cnt"] > 0 else None,
                "peak_power_w": round(st["peak_power_w"], 1) if st["peak_power_w"] is not None else None,
                "peak_temp_c": round(st["peak_temp_c"], 1) if st["peak_temp_c"] is not None else None,
                "occupied_gpu_hours": round(occupied_secs_by_host.get(alias, 0.0) / 3600.0, 2),
            })

        hosts_list.sort(key=lambda h: (h["avg_util_pct"] is None, -(h["avg_util_pct"] or 0.0), h["alias"]))

        bucket_utils = [b["cluster_util_pct"] for b in buckets_list if b["cluster_util_pct"] is not None]
        bucket_mem_used = [b["total_mem_used_gb"] for b in buckets_list if b["total_mem_used_gb"] is not None]
        bucket_mem_tot = [b["total_mem_total_gb"] for b in buckets_list if b["total_mem_total_gb"] is not None]
        bucket_powers = [b["total_power_w"] for b in buckets_list if b["total_power_w"] is not None]
        max_online_gpus = max((b["online_gpus"] for b in buckets_list), default=0)

        return {
            "cutoff": round(cutoff_ts, 3),
            "now": round(now_ts, 3),
            "bucket_seconds": bucket_secs,
            "kpi": {
                "host_count": len(hosts_list),
                "max_online_gpus": max_online_gpus,
                "avg_util_pct": round(sum(bucket_utils) / len(bucket_utils), 1) if bucket_utils else None,
                "peak_util_pct": round(max(bucket_utils), 1) if bucket_utils else None,
                "peak_mem_used_gb": round(max(bucket_mem_used), 2) if bucket_mem_used else None,
                "max_mem_total_gb": round(max(bucket_mem_tot), 2) if bucket_mem_tot else None,
                "avg_power_w": round(sum(bucket_powers) / len(bucket_powers), 1) if bucket_powers else None,
                "peak_power_w": round(max(bucket_powers), 1) if bucket_powers else None,
                "estimated_kwh": estimated_kwh,
                "active_users_count": len(users_list),
                "total_gpu_hours": round(total_gpu_hours, 2),
                "total_sessions_count": total_sessions_count,
            },
            "buckets": buckets_list,
            "hosts": hosts_list,
            "users": users_list,
        }
