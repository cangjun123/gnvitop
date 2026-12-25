from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from tests.test_cluster_and_notify import _ensure_optional_test_deps

_ensure_optional_test_deps()

from gnvitop import server
from gnvitop.history import HistoryStore


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.legacy = Path(self.temp.name) / "history.jsonl"
        self.now = time.time()
        self.store = HistoryStore(self.legacy, 7 * 86400, 3600)

    def sample(self, timestamp=None, alias="host-a", **values):
        return {"alias": alias, "timestamp": self.now if timestamp is None else timestamp, **values}

    def test_import_preserves_original_and_runs_once_across_restarts(self):
        samples = [self.sample(self.now - 10), self.sample(self.now - 20),
                   self.sample(alias="host-b"), self.sample(self.now - 8 * 86400)]
        contents = "\n".join(json.dumps(s) for s in samples)
        contents += '\ninvalid\nnull\n[]\n{"alias":"host-a","timestamp":"nan"}\n'
        self.legacy.write_text(contents, encoding="utf-8")
        points = self.store.load("host-a", self.now - 3600, 1200)
        self.assertEqual([p["timestamp"] for p in points], [self.now - 20, self.now - 10])
        self.assertEqual(self.legacy.read_text(encoding="utf-8"), contents)
        restarted = HistoryStore(self.legacy, 7 * 86400, 3600)
        with patch("gnvitop.history.open", side_effect=AssertionError("must not rescan JSONL")):
            self.assertEqual(restarted.load("host-a", self.now - 3600, 1200), points)
        with closing(sqlite3.connect(self.store.path)) as conn, conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM samples").fetchone()[0], 3)

    def test_failed_import_rolls_back_and_can_retry_without_duplicates(self):
        self.legacy.write_text(json.dumps(self.sample()) + "\n", encoding="utf-8")
        original_import = self.store._import_legacy

        def fail_after_import(conn):
            original_import(conn)
            raise OSError("interrupted import")

        with patch.object(self.store, "_import_legacy", side_effect=fail_after_import):
            with self.assertRaises(OSError):
                self.store.prepare()
        self.assertEqual(len(self.store.load("host-a", self.now - 3600, 1200)), 1)

    def test_query_uses_index_and_only_decodes_bounded_results(self):
        samples = [self.sample(self.now - i, gpu_temperatures_c={"0": 55 + i % 20, "2": 70}) for i in range(3000)]
        samples += [self.sample(self.now - i, alias="host-b") for i in range(3000)]
        self.store.record(samples, self.now)
        with patch("gnvitop.history.json.loads", wraps=json.loads) as decode:
            points = self.store.load("host-a", self.now - 3600, 1200)
        self.assertEqual(len(points), 1200)
        self.assertEqual(decode.call_count, 1200)
        self.assertEqual(points[0]["timestamp"], self.now - 2999)
        self.assertEqual(points[-1]["timestamp"], self.now)
        self.assertEqual(points[-1]["gpu_temperatures_c"], {"0": 55, "2": 70})
        self.assertEqual(points, sorted(points, key=lambda p: p["timestamp"]))
        self.assertEqual({p["alias"] for p in points}, {"host-a"})
        self.assertEqual(len(self.store.load("host-a", self.now - 10, 1200)), 11)
        with closing(sqlite3.connect(self.store.path)) as conn, conn:
            plan = conn.execute(
                "EXPLAIN QUERY PLAN SELECT id FROM samples WHERE alias = ? AND timestamp >= ? ORDER BY timestamp, id",
                ("host-a", self.now - 3600),
            ).fetchall()
        self.assertTrue(any("COVERING INDEX samples_host_time" in row[-1] for row in plan))

    def test_readers_do_not_wait_for_a_writer_transaction(self):
        self.store.record([self.sample(gpu_temperatures_c={"0": 50})], self.now)
        with closing(sqlite3.connect(self.store.path)) as writer, writer:
            writer.execute("BEGIN IMMEDIATE")
            writer.execute("DELETE FROM samples")
            with ThreadPoolExecutor(max_workers=1) as pool:
                points = pool.submit(self.store.load, "host-a", self.now - 3600, 1200).result(timeout=3)
        self.assertEqual(len(points), 1)

    def test_concurrent_initialization_reads_and_writes(self):
        self.legacy.write_text(json.dumps(self.sample(self.now - 1)) + "\n", encoding="utf-8")
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = []
            for i in range(12):
                futures.append(pool.submit(self.store.record, [self.sample(self.now + i)], self.now))
                futures.append(pool.submit(self.store.load, "host-a", self.now - 3600, 1200))
            for future in futures:
                future.result(timeout=5)
        self.assertEqual(len(self.store.load("host-a", self.now - 3600, 1200)), 13)

    def test_retention_and_empty_store(self):
        self.assertEqual(self.store.load("host-a", 0, 1200), [])
        self.store.record([self.sample(self.now - 8 * 86400), self.sample()], self.now)
        self.assertEqual(len(self.store.load("host-a", 0, 1200)), 1)
        self.store.record([self.sample(self.now + 8 * 86400)], self.now + 8 * 86400)
        self.assertEqual(len(self.store.load("host-a", 0, 1200)), 1)

    def test_temperature_sampling_and_api_ranges(self):
        host = {"alias": "host-a", "status": "ok", "gpus": [
            {"index": index, "temperature_c": value}
            for index, value in enumerate([50, "70.4", None, -1, "N/A", float("nan"), float("inf"), 0])
        ]}
        with patch.object(server, "HISTORY_PATH", str(self.legacy)), patch.object(server, "_history_store", None):
            server.record_history([host], self.now - 7200)
            server.record_history([host], self.now)
            client = server.app.test_client()
            self.assertEqual(client.get("/api/history").status_code, 400)
            for key, count in [("1h", 1), ("6h", 2), ("24h", 2), ("7d", 2), ("invalid", 1)]:
                response = client.get("/api/history", query_string={"host": "host-a", "range": key})
                self.assertEqual(response.status_code, 200)
                points = response.get_json()["points"]
                self.assertEqual(len(points), count)
                self.assertEqual(points[-1]["gpu_temperatures_c"], {
                    "0": 50, "1": 70.4, "2": None, "3": None, "4": None, "5": None, "6": None, "7": 0,
                })
                self.assertNotIn("gpu_temp_avg_c", points[-1])
                self.assertNotIn("gpu_temp_max_c", points[-1])
            self.assertEqual(client.get("/api/history?host=unknown").get_json()["points"], [])
        for values in [[], [None, -1, "N/A"]]:
            sample = server._history_sample({"gpus": [
                {"index": i, "temperature_c": v} for i, v in enumerate(values)
            ]}, self.now)
            self.assertEqual(sample["gpu_temperatures_c"], {str(i): None for i in range(len(values))})

    def test_temperatures_stay_with_gpu_index_when_cards_reorder_or_disappear(self):
        def host(gpus):
            return {"alias": "host-a", "gpus": [{"index": i, "temperature_c": t} for i, t in gpus]}

        with patch.object(server, "HISTORY_PATH", str(self.legacy)), patch.object(server, "_history_store", None):
            server.record_history([host([(2, 72), (0, 50)])], self.now - 30)
            server.record_history([host([(0, 51), (2, 73)])], self.now - 20)
            server.record_history([host([(2, 74)])], self.now - 10)
            server.record_history([host([])], self.now)
            server._history_store = None  # Reopen the persisted store.
            points = server.app.test_client().get("/api/history?host=host-a").get_json()["points"]
        self.assertEqual([point["gpu_temperatures_c"] for point in points], [
            {"0": 50, "2": 72}, {"0": 51, "2": 73}, {"2": 74}, {},
        ])

    def test_unsupported_nvidia_smi_readings_are_unknown_not_fatal(self):
        gpus = server._build_gpus(
            "0, NVIDIA A40, 46068, 44633, 867, 0, 39\n"
            "3, NVIDIA A40, 46068, 42749, 2751, [N/A], [N/A]"
        )
        self.assertEqual([g["index"] for g in gpus], [0, 3])
        self.assertEqual((gpus[0]["gpu_utilization_pct"], gpus[0]["temperature_c"]), (0, 39))
        self.assertEqual((gpus[1]["gpu_utilization_pct"], gpus[1]["temperature_c"]), (None, None))
        self.assertEqual(gpus[1]["memory_used_mb"], 42749)
        sample = server._history_sample({"gpus": gpus}, self.now)
        self.assertEqual(sample["gpu_util_avg"], 0)
        self.assertEqual(sample["gpu_temperatures_c"], {"0": 39, "3": None})

    def test_power_and_fan_parsing_for_nvidia_and_metax(self):
        nv_gpus = server._build_gpus(
            "0, NVIDIA RTX 4090, 24564, 18200, 6100, 92, 68, 342.65, 450.00, 74\n"
            "1, NVIDIA A100-SXM4-80GB, 81920, 40000, 41920, 80, 54, 295.4, 400.0, [N/A]"
        )
        self.assertEqual(nv_gpus[0]["power_draw_w"], 342.6)
        self.assertEqual(nv_gpus[0]["power_limit_w"], 450.0)
        self.assertEqual(nv_gpus[0]["fan_speed_pct"], 74.0)
        # Passive server GPU reports [N/A] fan -> None without error
        self.assertEqual(nv_gpus[1]["power_draw_w"], 295.4)
        self.assertIsNone(nv_gpus[1]["fan_speed_pct"])

        mx_out = (
            "| 0       MetaX C500  Off | 0000:0e:00.0 | 85%  Native |\n"
            "| 58C  218W / 350W  P0    | 32000/65536 MiB | Available |\n"
        )
        mx_gpus = server._build_mx_gpus(mx_out)
        self.assertEqual(len(mx_gpus), 1)
        self.assertEqual(mx_gpus[0]["power_draw_w"], 218.0)
        self.assertEqual(mx_gpus[0]["power_limit_w"], 350.0)
        self.assertIsNone(mx_gpus[0]["fan_speed_pct"])

    def test_process_sessions_merge_peak_vram_pid_reuse_and_3d_api(self):
        def make_host(mem_mb, elapsed_s, cmd="python /workspace/train_sft.py --lr 2e-5"):
            return {
                "alias": "gpu-srv",
                "hostname": "10.0.0.8",
                "status": "ok",
                "gpus": [
                    {
                        "index": 0,
                        "name": "RTX 4090",
                        "memory_total_mb": 24564,
                        "memory_used_mb": mem_mb,
                        "memory_free_mb": 24564 - mem_mb,
                        "gpu_utilization_pct": 96,
                        "temperature_c": 67,
                        "power_draw_w": 330.5,
                        "power_limit_w": 450.0,
                        "fan_speed_pct": 68.0,
                        "processes": [
                            {
                                "pid": 43210,
                                "user": "alice",
                                "gpu_memory_mb": mem_mb,
                                "elapsed_seconds": elapsed_s,
                                "command": cmd,
                            }
                        ],
                    }
                ],
                "system": {
                    "cpu": {"usage_pct": 42.0, "cores": 32, "load1": 6.4},
                    "memory": {"total_bytes": 128 * 1024**3, "used_bytes": 64 * 1024**3, "usage_pct": 50.0},
                    "disk": {"total_bytes": 1000 * 1024**3, "free_bytes": 400 * 1024**3, "usage_pct": 60.0},
                },
            }

        t0 = self.now - 3600
        with patch.object(server, "HISTORY_PATH", str(self.legacy)), patch.object(server, "_history_store", None):
            # Three consecutive polls 30s apart for the same training job -> merged into 1 session with peak_mem_mb=21500
            server.record_history([make_host(14000, 30)], timestamp=t0)
            server.record_history([make_host(21500, 60)], timestamp=t0 + 30)
            server.record_history([make_host(19000, 90)], timestamp=t0 + 60)

            # Simulate PID 43210 reused later by a different script -> splits into a 2nd session
            server.record_history([make_host(8000, 5, cmd="python eval_bench.py")], timestamp=t0 + 120)

            client = server.app.test_client()
            resp = client.get("/api/history", query_string={"host": "gpu-srv", "range": "3d"})
            self.assertEqual(resp.status_code, 200)
            body = resp.get_json()

            self.assertEqual(body["range"], "3d")
            self.assertEqual(len(body["points"]), 4)
            latest_pt = body["points"][-1]
            self.assertEqual(latest_pt["gpu_power_w"], {"0": 330.5})
            self.assertEqual(latest_pt["gpu_fan_pct"], {"0": 68.0})
            self.assertEqual(latest_pt["gpu_users"]["0"][0]["u"], "alice")
            self.assertEqual(latest_pt["gpu_users"]["0"][0]["c"], "eval_bench.py")

            sessions = body["sessions"]
            self.assertEqual(len(sessions), 2)
            # Ordered newest first: eval_bench.py then train_sft.py
            self.assertIn("eval_bench.py", sessions[0]["command"])
            self.assertIn("train_sft.py", sessions[1]["command"])
            self.assertEqual(sessions[1]["peak_mem_mb"], 21500.0)
            self.assertEqual(sessions[1]["last_mem_mb"], 19000.0)


if __name__ == "__main__":
    unittest.main()
