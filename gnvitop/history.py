"""Indexed dashboard history with a one-time import of legacy JSONL samples."""

from contextlib import closing
import json
import math
import os
import sqlite3
import threading
import time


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
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS ps_lookup ON process_sessions(alias, gpu_index, pid, user, last_seen)"
                )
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
