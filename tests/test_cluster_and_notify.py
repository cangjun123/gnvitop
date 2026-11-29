import base64
import json
from pathlib import Path
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch


def _ensure_optional_test_deps():
    """Provide lightweight shims only if running under a bare Python without flask/paramiko."""
    try:
        import flask  # noqa: F401
    except ModuleNotFoundError:
        import urllib.parse as _up

        flask_mod = types.ModuleType("flask")

        class _DummyResponse:
            def __init__(self, data=b"", status=200, mimetype=None, headers=None):
                self.status_code = status
                self.mimetype = mimetype
                self.headers = headers or {}
                self._data = data.encode("utf-8") if isinstance(data, str) else data

            def get_json(self):
                return json.loads(self._data.decode("utf-8"))

        _req_state = {"args": {}, "json": None}

        class _DummyReq:
            @property
            def args(self):
                return _req_state["args"]

            def get_json(self, silent=False):
                return _req_state["json"]

        class _DummyClient:
            def __init__(self, app):
                self.app = app

            def _call(self, method, url, query_string=None, json_body=None):
                parsed = _up.urlsplit(url)
                path = parsed.path
                args = {k: v[0] for k, v in _up.parse_qs(parsed.query).items()}
                if isinstance(query_string, dict):
                    args.update({k: str(v) for k, v in query_string.items()})
                _req_state["args"] = args
                _req_state["json"] = json_body
                entry = self.app.routes.get((path, method))
                if not entry:
                    return _DummyResponse(b"{}", status=404)
                res = entry()
                if isinstance(res, tuple):
                    resp_obj, code = res
                    resp_obj.status_code = code
                    return resp_obj
                return res

            def get(self, url, query_string=None):
                return self._call("GET", url, query_string=query_string)

            def post(self, url, json=None):
                return self._call("POST", url, json_body=json)

        class _DummyFlask:
            def __init__(self, name):
                self.name = name
                self.routes = {}
                self.logger = types.SimpleNamespace(exception=lambda *a, **kw: None)

            def route(self, rule, methods=None):
                def decorator(fn):
                    for m in (methods or ["GET"]):
                        self.routes[(rule, m.upper())] = fn
                    return fn
                return decorator

            def test_client(self):
                return _DummyClient(self)

        flask_mod.Flask = _DummyFlask
        flask_mod.Response = _DummyResponse
        flask_mod.jsonify = lambda obj: _DummyResponse(json.dumps(obj), mimetype="application/json")
        flask_mod.request = _DummyReq()
        sys.modules["flask"] = flask_mod

    try:
        import paramiko  # noqa: F401
    except ModuleNotFoundError:
        p_mod = types.ModuleType("paramiko")

        class SSHException(Exception):
            pass

        class AuthenticationException(SSHException):
            pass

        p_mod.SSHException = SSHException
        p_mod.AuthenticationException = AuthenticationException
        p_mod.AutoAddPolicy = lambda: None
        p_mod.SSHClient = object
        p_mod.ProxyCommand = object
        sys.modules["paramiko"] = p_mod


_ensure_optional_test_deps()

from gnvitop import notifier, prompt_builder, server  # noqa: E402


class PromptBuilderTests(unittest.TestCase):
    def setUp(self):
        self.now = 1796000000.0
        self.config = {
            "monitor_local": False,
            "local_disk_path": "~",
            "zones": [
                {
                    "name": "网段A",
                    "connectivity": "lan",
                    "proxy_host": "",
                    "proxy_port": 7890,
                    "proxy_url": "",
                    "note": "实验室核心机房",
                },
                {
                    "name": "网段B",
                    "connectivity": "tailscale",
                    "proxy_host": "gw-b1",
                    "proxy_port": 7890,
                    "proxy_url": "",
                    "note": "跨校区机房",
                },
            ],
            "hosts": [
                {
                    "alias": "srv-a1",
                    "hostname": "192.168.1.11",
                    "user": "alice",
                    "port": 22,
                    "enabled": True,
                    "disk_path": "/data",
                    "zone": "网段A",
                    "lan_ip": "192.168.1.11",
                    "egress_mode": "direct",
                    "python_env": "/opt/conda/envs/pt/bin/python",
                    "workdir": "/data/runs",
                    "agent_enabled": True,
                    "allowed_gpus": [2, 3],
                    "agent_note": "0,1 号卡留给组里同学",
                },
                {
                    "alias": "gw-b1",
                    "hostname": "100.64.0.21",
                    "user": "bob",
                    "port": 22,
                    "enabled": True,
                    "disk_path": "~",
                    "zone": "网段B",
                    "lan_ip": "192.168.2.10",
                    "egress_mode": "direct",
                    "agent_enabled": False,
                    "allowed_gpus": None,
                },
                {
                    "alias": "srv-b2",
                    "hostname": "100.64.0.22",
                    "user": "bob",
                    "port": 22,
                    "enabled": True,
                    "disk_path": "/nvme",
                    "zone": "网段B",
                    "lan_ip": "192.168.2.22",
                    "egress_mode": "peer_proxy",
                    "egress_peer": "gw-b1",
                    "egress_port": 7890,
                    "python_env": "/opt/conda/envs/llm/bin/python",
                    "workdir": "/nvme/exp",
                    "agent_enabled": True,
                    "allowed_gpus": [0, 1],
                },
                {
                    "alias": "rent-h800",
                    "hostname": "connect.example.com",
                    "user": "root",
                    "port": 38122,
                    "enabled": True,
                    "disk_path": "/root/autodl-tmp",
                    "zone": "临时租用",
                    "egress_mode": "direct",
                    "is_ephemeral": True,
                    "expires_at": time.strftime("%Y-%m-%dT%H:%M", time.localtime(self.now + 5 * 3600)),
                    "agent_enabled": True,
                    "allowed_gpus": None,
                },
            ],
            "agent_config": {
                "master_host": "srv-a1",
                "master_zone": "网段A",
                "modelscope_repo": "my-org/ckpt-hub",
                "transfer_note": "跨网段大文件统一走 ModelScope。",
                "extra_rules": "统一使用 bf16 精度。",
                "include_notify_cmd": True,
                "active_preset": "default",
                "presets": [
                    {
                        "id": "sweep",
                        "name": "超参搜索专项",
                        "task_note": "单卡跑满即可，不要占双卡。",
                        "enabled_hosts": ["srv-b2"],
                        "host_gpus": {"srv-b2": [1]},
                    }
                ],
            },
            "webhook_config": {"enabled": True},
        }
        self.live_hosts = [
            {
                "alias": "srv-a1",
                "status": "ok",
                "gpus": [
                    {"index": i, "name": "NVIDIA RTX 4090", "memory_total_mb": 24576, "memory_free_mb": 24000}
                    for i in range(4)
                ],
                "system": {"disk": {"path": "/data", "free_bytes": 500 * 1024**3, "total_bytes": 1000 * 1024**3}},
            },
            {
                "alias": "srv-b2",
                "status": "ok",
                "gpus": [
                    {"index": 0, "name": "MetaX C500", "memory_total_mb": 65536, "memory_free_mb": 64000},
                    {"index": 1, "name": "MetaX C500", "memory_total_mb": 65536, "memory_free_mb": 64000},
                    {"index": 2, "name": "MetaX C500", "memory_total_mb": 65536, "memory_free_mb": 1000},
                ],
                "system": {},
            },
        ]

    def test_default_prompt_is_clean_without_forced_cmd_or_fake_workdir(self):
        md = prompt_builder.build_agent_prompt(self.config, live_hosts=self.live_hosts, now_ts=self.now)
        self.assertIn("my-org/ckpt-hub", md)
        self.assertIn("gnvitop --notify", md)
        # srv-a1 allows [2, 3] and notes unavailable [0, 1]
        self.assertIn("`GPU 2, 3`", md)
        self.assertIn("不可用卡：`GPU 0, 1`", md)
        # gw-b1 has agent_enabled=False so must not appear as an allocatable host card,
        # while srv-b2 borrows gw-b1's LAN IP 192.168.2.10:7890!
        self.assertNotIn("### [gw-b1]", md)
        self.assertIn("http://192.168.2.10:7890", md)
        # By default ("standard" style), no bash CUDA_VISIBLE_DEVICES block and no fake ~/agent_runs on rent-h800!
        self.assertNotIn("CUDA_VISIBLE_DEVICES", md)
        self.assertNotIn("MACA_VISIBLE_DEVICES", md)
        self.assertNotIn("~/agent_runs", md)
        # Filled workdir on srv-a1 IS shown when show_env=True
        self.assertIn("/data/runs", md)
        # Ephemeral countdown
        self.assertIn("剩余约 5.0 小时", md)

    def test_strict_style_and_custom_user_templates_and_field_toggles(self):
        # 1. Strict style turns on command blocks & device env vars
        strict_cfg = json.loads(json.dumps(self.config))
        strict_cfg["agent_config"]["prompt_options"] = {"style": "strict"}
        strict_md = prompt_builder.build_agent_prompt(strict_cfg, live_hosts=self.live_hosts, now_ts=self.now)
        self.assertIn("CUDA_VISIBLE_DEVICES=", strict_md)
        self.assertIn("MACA_VISIBLE_DEVICES=", strict_md)
        self.assertIn("100.64.0.0/10", strict_md)

        # 2. Turning show_env=False hides filled workdir & python_env completely
        no_env_cfg = json.loads(json.dumps(self.config))
        no_env_cfg["agent_config"]["prompt_options"] = {"style": "standard", "show_env": False, "show_rules": False}
        no_env_md = prompt_builder.build_agent_prompt(no_env_cfg, live_hosts=self.live_hosts, now_ts=self.now)
        self.assertNotIn("/data/runs", no_env_md)
        self.assertNotIn("/opt/conda/envs", no_env_md)
        self.assertNotIn("使用说明", no_env_md)

        # 3. Fully custom user doc_template & host_template
        custom_cfg = json.loads(json.dumps(self.config))
        custom_cfg["agent_config"]["prompt_options"] = {
            "style": "custom",
            "doc_template": "# 自定义集群 ({{host_count}} 台)\n{{hosts_section}}",
            "host_template": "* {{alias}} [{{zone}}] -> 卡: {{allowed_gpus}} {{proxy_url}}",
        }
        custom_md = prompt_builder.build_agent_prompt(custom_cfg, live_hosts=self.live_hosts, now_ts=self.now)
        self.assertIn("# 自定义集群 (3 台)", custom_md)
        self.assertIn("* srv-a1 [网段A] -> 卡: 2, 3", custom_md)
        self.assertIn("* srv-b2 [网段B] -> 卡: 0, 1 http://192.168.2.10:7890", custom_md)

    def test_preset_override_and_file_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "sub" / "CLUSTER_PROMPT.md"
            written = prompt_builder.write_agent_prompt_file(
                self.config, live_hosts=self.live_hosts, preset_id="sweep", target_path=str(out_file)
            )
            text = Path(written).read_text(encoding="utf-8")
            self.assertIn("超参搜索专项", text)
            self.assertIn("单卡跑满即可", text)
            self.assertNotIn("### [srv-a1]", text)
            self.assertIn("### [srv-b2]", text)
            self.assertIn("`GPU 1`", text)
            self.assertIn("不可用卡：`GPU 0, 2`", text)


class NotifierTests(unittest.TestCase):
    def test_ntfy_endpoint_normalization_and_utf8_json_publish(self):
        url, topic = notifier._resolve_ntfy_endpoint("https://ntfy.mydomain.com/gpu-alerts", "")
        self.assertEqual(url, "https://ntfy.mydomain.com/")
        self.assertEqual(topic, "gpu-alerts")

        url2, topic2 = notifier._resolve_ntfy_endpoint("https://ntfy.mydomain.com/gpu-alerts", "gpu-alerts")
        self.assertEqual(url2, "https://ntfy.mydomain.com/")
        self.assertEqual(topic2, "gpu-alerts")

        captured = {}

        class _FakeResp:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): pass

        def fake_urlopen(req, timeout=12):
            captured["url"] = req.full_url
            captured["headers"] = dict(req.header_items())
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeResp()

        wh = {
            "provider": "ntfy",
            "ntfy_server": "https://ntfy.mydomain.com",
            "ntfy_topic": "lab-gpu",
            "ntfy_auth_type": "token",
            "ntfy_token": "tk_secret123",
            "ntfy_priority": 4,
            "ntfy_tags": "computer,tada",
        }
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            ok, detail = notifier.send_notification(wh, "中文标题测试", "server-b2 训练完成！")
        self.assertTrue(ok)
        self.assertIn("200", detail)
        self.assertEqual(captured["url"], "https://ntfy.mydomain.com/")
        self.assertEqual(captured["body"]["topic"], "lab-gpu")
        self.assertEqual(captured["body"]["title"], "中文标题测试")
        self.assertEqual(captured["body"]["message"], "server-b2 训练完成！")
        self.assertEqual(captured["body"]["priority"], 4)
        self.assertEqual(captured["body"]["tags"], ["computer", "tada"])
        self.assertEqual(captured["headers"].get("Authorization"), "Bearer tk_secret123")

    def test_monitor_edge_detection_streaks_and_whitelist(self):
        sent = []

        def fake_sender(wh, title, message, event_type="manual", host="", priority=None, tags=None):
            sent.append((event_type, host, title, message))
            return True, "ok"

        mon = notifier.NotificationMonitor(sender=fake_sender)
        t0 = 1796000000.0
        cfg = {
            "hosts": [
                {
                    "alias": "srv-1",
                    "allowed_gpus": [1],  # GPU 0 is forbidden, GPU 1 is allowed
                    "is_ephemeral": True,
                    "expires_at": time.strftime("%Y-%m-%dT%H:%M", time.localtime(t0 + 3600)),
                }
            ],
            "webhook_config": {
                "enabled": True,
                "confirm_samples": 2,
                "cooldown_minutes": 30,
                "events": {
                    "gpu_idle": True,
                    "gpu_idle_allowed_only": True,
                    "gpu_idle_watched_only": False,
                    "host_offline": True,
                    "host_recover": True,
                    "disk_low": True,
                    "disk_low_gb": 20.0,
                    "ephemeral_expiring": True,
                    "ephemeral_warn_hours": 2.0,
                },
            },
        }

        def make_sample(gpu0_used, gpu1_used, status="ok", free_disk_gb=100):
            return [{
                "alias": "srv-1",
                "status": status,
                "error": "timeout" if status == "error" else None,
                "gpus": [
                    {"index": 0, "name": "A100", "memory_total_mb": 80000, "memory_used_mb": gpu0_used, "memory_free_mb": 80000 - gpu0_used, "gpu_utilization_pct": 90 if gpu0_used > 5000 else 0},
                    {"index": 1, "name": "A100", "memory_total_mb": 80000, "memory_used_mb": gpu1_used, "memory_free_mb": 80000 - gpu1_used, "gpu_utilization_pct": 90 if gpu1_used > 5000 else 0},
                ],
                "system": {"disk": {"path": "/data", "total_bytes": 500 * 1024**3, "free_bytes": int(free_disk_gb * 1024**3)}},
            }]

        # Pass 1: Both GPUs start busy; ephemeral has 1h left -> fires ephemeral warning once, NO gpu_idle
        mon.evaluate(make_sample(70000, 70000), cfg, now_ts=t0)
        self.assertEqual([e[0] for e in sent], ["ephemeral_expiring"])
        sent.clear()

        # Pass 2: Both GPUs become idle (1st sample < confirm_samples=2) -> not yet notified
        mon.evaluate(make_sample(100, 100), cfg, now_ts=t0 + 30)
        self.assertEqual(sent, [])

        # Pass 3: Both GPUs still idle (2nd sample == confirm_samples=2) -> ONLY GPU 1 notified (GPU 0 blocked by allowed_gpus=[1])!
        mon.evaluate(make_sample(100, 100), cfg, now_ts=t0 + 60)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][0], "gpu_idle")
        self.assertIn("GPU 1", sent[0][3])
        self.assertNotIn("GPU 0", sent[0][3])
        sent.clear()

        # Offline streak (2 consecutive errors -> offline alert, then recovery -> recover alert)
        mon.evaluate(make_sample(0, 0, status="error"), cfg, now_ts=t0 + 90)
        self.assertEqual(sent, [])
        mon.evaluate(make_sample(0, 0, status="error"), cfg, now_ts=t0 + 120)
        self.assertEqual([e[0] for e in sent], ["host_offline"])
        sent.clear()
        mon.evaluate(make_sample(0, 0, status="ok"), cfg, now_ts=t0 + 150)
        self.assertEqual([e[0] for e in sent], ["host_recover"])


class ServerConfigAndCacheReconcileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg_path = str(Path(self.tmp.name) / "servers.json")
        self.sec_path = str(Path(self.tmp.name) / ".secret")
        self.ssh_path = str(Path(self.tmp.name) / "ssh_config")

    def test_encrypted_credentials_and_legacy_save_preservation(self):
        with patch.object(server, "SERVER_CONFIG_PATH", self.cfg_path), \
             patch.object(server, "SECRET_KEY_PATH", self.sec_path), \
             patch.object(server, "SSH_CONFIG_PATH", self.ssh_path):
            server.save_server_config(
                [{"alias": "h1", "hostname": "10.0.0.1", "password": "pw1", "zone": "网段A", "allowed_gpus": [0, 2]}],
                monitor_local=False,
                zones=[{"name": "网段A", "connectivity": "lan"}],
                agent_config={"modelscope_repo": "org/repo"},
                webhook_config={"enabled": True, "ntfy_token": "tk_abc", "ntfy_password": "npw"},
            )
            raw_on_disk = json.loads(Path(self.cfg_path).read_text(encoding="utf-8"))
            self.assertTrue(raw_on_disk["hosts"][0]["password"].startswith(server.PASSWORD_ENC_PREFIX))
            self.assertTrue(raw_on_disk["webhook_config"]["ntfy_token"].startswith(server.PASSWORD_ENC_PREFIX))
            self.assertTrue(raw_on_disk["webhook_config"]["ntfy_password"].startswith(server.PASSWORD_ENC_PREFIX))

            # Calling legacy 4-arg save_server_config must NOT wipe zones, agent_config, or webhook_config!
            server.save_server_config(
                [{"alias": "h1", "hostname": "10.0.0.1", "password": "pw1", "zone": "网段A", "allowed_gpus": [0, 2]}],
                monitor_local=False,
            )
            loaded = server.load_config_payload()
            self.assertEqual(loaded["hosts"][0]["password"], "pw1")
            self.assertEqual(loaded["hosts"][0]["allowed_gpus"], [0, 2])
            self.assertEqual(loaded["zones"][0]["name"], "网段A")
            self.assertEqual(loaded["agent_config"]["modelscope_repo"], "org/repo")
            self.assertEqual(loaded["webhook_config"]["ntfy_token"], "tk_abc")
            self.assertEqual(loaded["webhook_config"]["ntfy_password"], "npw")

    def test_reconcile_cache_inserts_connecting_placeholder_and_removes_deleted_immediately(self):
        prev = {
            "monitor_local": False,
            "metrics": server.DEFAULT_METRICS,
            "local_disk_path": "~",
            "hosts": [
                {"alias": "keep-host", "hostname": "1.1.1.1", "port": 22, "enabled": True, "disk_path": "~", "metrics": server.DEFAULT_METRICS},
                {"alias": "drop-host", "hostname": "2.2.2.2", "port": 22, "enabled": True, "disk_path": "~", "metrics": server.DEFAULT_METRICS},
            ],
            "agent_config": {},
        }
        nxt = {
            "monitor_local": False,
            "metrics": server.DEFAULT_METRICS,
            "local_disk_path": "~",
            "hosts": [
                {"alias": "keep-host", "hostname": "1.1.1.1", "port": 22, "enabled": True, "zone": "网段A", "disk_path": "~", "metrics": server.DEFAULT_METRICS},
                {"alias": "new-host", "hostname": "3.3.3.3", "port": 22, "enabled": True, "zone": "网段B", "disk_path": "~", "metrics": server.DEFAULT_METRICS},
            ],
            "agent_config": {},
        }
        with server.cache_lock:
            server.cache["data"] = [
                {"alias": "keep-host", "status": "ok", "gpus": [{"index": 0}], "system": {}},
                {"alias": "drop-host", "status": "ok", "gpus": [], "system": {}},
            ]
            server.cache["last_update"] = 100.0

        with patch.object(server, "_probe_selected_hosts_async") as mock_probe:
            server._reconcile_cache_after_config_change(prev, nxt)

        with server.cache_lock:
            by_alias = {h["alias"]: h for h in server.cache["data"]}

        self.assertNotIn("drop-host", by_alias)
        self.assertEqual(by_alias["keep-host"]["status"], "ok")
        self.assertEqual(by_alias["keep-host"]["zone"], "网段A")
        self.assertEqual(by_alias["new-host"]["status"], "connecting")
        self.assertEqual(by_alias["new-host"]["zone"], "网段B")
        # Only new-host should be queued for immediate fast probe!
        dirty_passed = mock_probe.call_args[0][2]
        self.assertEqual([h["alias"] for h in dirty_passed], ["new-host"])

    def test_flask_endpoints_save_preview_auto_export_and_notify_test(self):
        prompt_out = str(Path(self.tmp.name) / "AUTO_CLUSTER.md")
        with patch.object(server, "SERVER_CONFIG_PATH", self.cfg_path), \
             patch.object(server, "SECRET_KEY_PATH", self.sec_path), \
             patch.object(server, "SSH_CONFIG_PATH", self.ssh_path), \
             patch.object(server, "_probe_selected_hosts_async"), \
             patch.object(server.tunnel_manager, "sync"):
            client = server.app.test_client()
            resp = client.post("/api/config/hosts", json={
                "monitor_local": False,
                "hosts": [
                    {
                        "alias": "node-1",
                        "hostname": "192.168.1.50",
                        "user": "ubuntu",
                        "password": "secret-ssh-password",
                        "zone": "网段A",
                        "allowed_gpus": [0, 1],
                    }
                ],
                "zones": [{"name": "网段A", "connectivity": "lan"}],
                "agent_config": {
                    "master_host": "localhost",
                    "auto_export_enabled": True,
                    "auto_export_path": prompt_out,
                },
                "webhook_config": {
                    "enabled": True,
                    "provider": "ntfy",
                    "ntfy_server": "https://ntfy.example.com",
                    "ntfy_topic": "my-topic",
                    "ntfy_auth_type": "token",
                    "ntfy_token": "tk_my_token",
                },
            })
            self.assertEqual(resp.status_code, 200)
            body = resp.get_json()
            self.assertEqual(body["hosts"][0]["has_password"], True)
            self.assertNotIn("password", body["hosts"][0])
            self.assertEqual(body["webhook_config"]["has_ntfy_token"], True)
            self.assertNotIn("ntfy_token", body["webhook_config"])
            self.assertTrue(Path(prompt_out).exists())
            self.assertIn("### [node-1]", Path(prompt_out).read_text(encoding="utf-8"))
            self.assertEqual(body["cached_hosts"][0]["alias"], "node-1")
            self.assertEqual(body["cached_hosts"][0]["status"], "connecting")

            # Test __KEEP__ preservation when testing notification
            with patch.object(server, "send_notification", return_value=(True, "HTTP 200")) as mock_send:
                test_resp = client.post("/api/notify/test", json={
                    "webhook_config": {
                        "provider": "ntfy",
                        "ntfy_server": "https://ntfy.example.com",
                        "ntfy_topic": "my-topic",
                        "ntfy_auth_type": "token",
                        "ntfy_token": "__KEEP__",
                    }
                })
                self.assertEqual(test_resp.status_code, 200)
                wh_used = mock_send.call_args[0][0]
                self.assertEqual(wh_used["ntfy_token"], "tk_my_token")


if __name__ == "__main__":
    unittest.main()
