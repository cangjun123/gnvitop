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

from gnvitop import notifier, prompt_builder, server, ssh_mesh  # noqa: E402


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


class Phase2PoolHangAndSshMeshTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        server._gpu_stall_since.clear()

    def test_ssh_connection_pool_reuse_reconnect_and_prune(self):
        pool = server.SshConnectionPool()
        created = []

        class _FakeChannel:
            def __init__(self, rc=0):
                self._rc = rc
                self.writes_closed = False

            def recv_exit_status(self):
                return self._rc

            def shutdown_write(self):
                self.writes_closed = True

        class _FakeStream:
            def __init__(self, data=b"", rc=0):
                self._data = data
                self.channel = _FakeChannel(rc=rc)
                self.written = []

            def read(self):
                return self._data

            def write(self, s):
                self.written.append(s)

            def flush(self):
                pass

        class _FakeTransport:
            def __init__(self, active=True):
                self.active = active
                self.keepalive = None

            def is_active(self):
                return self.active

            def set_keepalive(self, secs):
                self.keepalive = secs

        class _FakeClient:
            def __init__(self, fail_first_exec=False):
                self.transport = _FakeTransport(True)
                self.closed = False
                self.exec_calls = 0
                self.fail_next = fail_first_exec

            def get_transport(self):
                return self.transport

            def exec_command(self, cmd, timeout=None):
                self.exec_calls += 1
                if self.fail_next:
                    self.fail_next = False
                    raise server.paramiko.SSHException("stale channel")
                return (
                    _FakeStream(),
                    _FakeStream(f"ok:{self.exec_calls}:{cmd}".encode("utf-8"), rc=0),
                    _FakeStream(b""),
                )

            def close(self):
                self.closed = True
                self.transport.active = False

        def fake_open(host_info, hosts_by_alias=None):
            c = _FakeClient()
            created.append(c)
            return c, None

        host = {"alias": "srv-1", "hostname": "10.0.0.11", "port": 22, "user": "root", "enabled": True}
        with patch.object(server, "_open_host_ssh_session", side_effect=fake_open):
            # 1st call opens connection
            rc1, out1, _ = pool.exec_command(host, "cmd1")
            self.assertEqual(rc1, 0)
            self.assertEqual(out1, "ok:1:cmd1")
            self.assertEqual(len(created), 1)

            # 2nd call reuses existing live client without opening a new session
            rc2, out2, _ = pool.exec_command(host, "cmd2")
            self.assertEqual(rc2, 0)
            self.assertEqual(out2, "ok:2:cmd2")
            self.assertEqual(len(created), 1)

            # Simulate cached connection dropping mid-command -> transparent single reconnect
            created[0].fail_next = True
            rc3, out3, _ = pool.exec_command(host, "cmd3")
            self.assertEqual(rc3, 0)
            self.assertEqual(out3, "ok:1:cmd3")
            self.assertEqual(len(created), 2)
            self.assertTrue(created[0].closed)

            # Changing port or removing host prunes and closes pooled session
            pool.prune(
                [{"alias": "srv-1", "hostname": "10.0.0.11", "port": 2222, "user": "root", "enabled": True}],
                wait_close=True,
            )
            self.assertTrue(created[1].closed)

            # Non-blocking prune test: if a background probe is stuck dialing a dead host,
            # saving/pruning must return immediately (< 100ms) instead of hanging on entry["lock"]!
            import threading as _th
            dial_entered = _th.Event()
            release_dial = _th.Event()

            def slow_open(host_info, hosts_by_alias=None):
                dial_entered.set()
                release_dial.wait(timeout=5.0)
                c = _FakeClient()
                created.append(c)
                return c, None

            dead_host = {"alias": "dead-srv", "hostname": "10.99.99.99", "port": 22, "user": "root", "enabled": True}
            with patch.object(server, "_open_host_ssh_session", side_effect=slow_open):
                bg = _th.Thread(target=lambda: pool.exec_command(dead_host, "cmd"), daemon=True)
                bg.start()
                self.assertTrue(dial_entered.wait(timeout=2.0))

                t_start = time.monotonic()
                pool.prune([])  # User disables/deletes dead-srv and clicks Save
                elapsed_ms = (time.monotonic() - t_start) * 1000.0
                self.assertLess(elapsed_ms, 100.0)

                release_dial.set()
                bg.join(timeout=2.0)
                # Once the slow dial finally finishes, the disposed entry auto-closes its session
                self.assertTrue(created[-1].closed)

    def test_unified_probe_and_6col_process_parser_with_commas(self):
        sys_json = json.dumps({
            "cpu": {"cores": 32, "usage_pct": 18.5},
            "memory": {"total_bytes": 137438953472, "available_bytes": 103079215104, "usage_pct": 25.0},
            "disk": {"path": "/data", "total_bytes": 1099511627776, "free_bytes": 549755813888, "usage_pct": 50.0},
        })
        fake_raw = (
            f"{sys_json}\n"
            f"{server._UNIFIED_SPLIT}\n"
            "NVIDIA\n"
            "0, NVIDIA A100-SXM4-80GB, 81920, 42100, 39820, 95, 62\n"
            "1, NVIDIA A100-SXM4-80GB, 81920, 12400, 69520, 0, 44\n"
            "---SEP---\n"
            "10501,0,42000,alice,7325,python train.py --gpus 0,1 --lr 1e-4\n"
            "20888,1,12288,bob,python legacy_5col.py\n"
        )
        host = {"alias": "gpu-node", "hostname": "10.0.0.5", "user": "alice", "port": 22, "disk_path": "/data"}
        with patch.object(server.ssh_pool, "exec_command", return_value=(0, fake_raw, "")) as mock_exec:
            res = server.query_gpu(host)

        # Exactly 1 SSH exec_command round-trip per host!
        self.assertEqual(mock_exec.call_count, 1)
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["system"]["cpu"]["cores"], 32)
        self.assertEqual(res["system"]["disk"]["path"], "/data")
        self.assertEqual(len(res["gpus"]), 2)

        p0 = res["gpus"][0]["processes"][0]
        self.assertEqual(p0["pid"], 10501)
        self.assertEqual(p0["user"], "alice")
        self.assertEqual(p0["elapsed_seconds"], 7325)
        self.assertEqual(p0["command"], "python train.py --gpus 0,1 --lr 1e-4")

        # Legacy 5-column fallback remains intact
        p1 = res["gpus"][1]["processes"][0]
        self.assertEqual(p1["pid"], 20888)
        self.assertIsNone(p1["elapsed_seconds"])
        self.assertEqual(p1["command"], "python legacy_5col.py")

        # Regression guard: remote shell process queries must NEVER contain literal '\"$pid\"'
        # (raw-string escaping bug that broke `ps -p` and turned all process users into "unknown").
        for query_str in (server._PROC_QUERY, server._MX_PROC_QUERY, server._TPU_PROC_QUERY, server.COMBINED_CMD):
            self.assertNotIn(r'\"$pid\"', query_str)
        self.assertIn('ps -o user= -p "$pid"', server._PROC_QUERY)
        self.assertIn('ps -o user= -p "$pid"', server._MX_PROC_QUERY)
        self.assertIn('stat -c "%U" "/proc/$pid"', server._PROC_QUERY)

    def test_gpu_hang_annotation_and_notifier_alert(self):
        t0 = 1796000000.0
        sample = {
            "alias": "train-node",
            "status": "ok",
            "gpus": [
                {
                    "index": 0,
                    "name": "H100",
                    "memory_total_mb": 81920,
                    "memory_used_mb": 32768,
                    "memory_free_mb": 49152,
                    "gpu_utilization_pct": 0.0,
                    "processes": [
                        {
                            "pid": 9001,
                            "user": "alice",
                            "gpu_memory_mb": 32000,
                            "elapsed_seconds": 3600,
                            "command": "torchrun --nproc_per_node=4 pretrain.py",
                        }
                    ],
                }
            ],
        }
        def fake_sender(wh, title, message, event_type="manual", **kw):
            sent.append((event_type, title, message))
            return True, "ok"

        sent = []
        mon = notifier.NotificationMonitor(sender=fake_sender)
        cfg = {
            "hosts": [{"alias": "train-node"}],
            "webhook_config": {
                "enabled": True,
                "cooldown_minutes": 30,
                "events": {"gpu_idle": False, "gpu_hang": True, "gpu_hang_minutes": 20.0},
            },
        }

        # At t0: first stalled sample -> not yet suspected_hang, no alert
        server._annotate_gpu_hang_status(sample, hang_minutes=20.0, now_ts=t0)
        self.assertFalse(sample["gpus"][0]["suspected_hang"])
        self.assertEqual(sample["gpus"][0]["stalled_seconds"], 0)
        mon.evaluate([sample], cfg, now_ts=t0)
        self.assertEqual(sent, [])

        # 21 minutes later still at 0% util + 32 GB VRAM -> flagged as suspected_hang & alert sent
        server._annotate_gpu_hang_status(sample, hang_minutes=20.0, now_ts=t0 + 21 * 60)
        self.assertTrue(sample["gpus"][0]["suspected_hang"])
        self.assertEqual(sample["gpus"][0]["stalled_seconds"], 21 * 60)
        mon.evaluate([sample], cfg, now_ts=t0 + 21 * 60)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][0], "gpu_hang")
        self.assertIn("疑似卡死", sent[0][1])
        self.assertIn("torchrun", sent[0][2])

        # Once utilization recovers, hang flag clears immediately
        sample["gpus"][0]["gpu_utilization_pct"] = 88.0
        server._annotate_gpu_hang_status(sample, hang_minutes=20.0, now_ts=t0 + 22 * 60)
        self.assertFalse(sample["gpus"][0]["suspected_hang"])
        self.assertEqual(sample["gpus"][0]["stalled_seconds"], 0)

    def test_ssh_mesh_lan_resolution_managed_config_probe_and_provision(self):
        src_a = {"alias": "srv-a1", "hostname": "100.64.0.1", "lan_ip": "192.168.10.11", "zone": "机房A"}
        dst_a = {"alias": "srv-a2", "hostname": "100.64.0.2", "lan_ip": "192.168.10.12", "zone": "机房A", "port": 2222, "user": "ubuntu"}
        dst_b = {"alias": "srv-b1", "hostname": "100.64.0.9", "lan_ip": "192.168.20.9", "zone": "机房B", "port": 22, "user": "root"}

        # Same non-ephemeral zone prefers lan_ip; cross-zone uses hostname (Tailscale/public)
        h_same, p_same, u_same, _ = ssh_mesh.resolve_target_for_source(src_a, dst_a)
        self.assertEqual((h_same, p_same, u_same), ("192.168.10.12", 2222, "ubuntu"))
        h_cross, p_cross, u_cross, _ = ssh_mesh.resolve_target_for_source(src_a, dst_b)
        self.assertEqual((h_cross, p_cross, u_cross), ("100.64.0.9", 22, "root"))

        # Managed ~/.ssh/config block upsert preserves user custom config and updates idempotently
        hand_written = "Host github.com\n    User git\n"
        b1 = ssh_mesh.format_ssh_host_block("srv-a2", "192.168.10.12", port=2222, user="ubuntu")
        merged1 = ssh_mesh.upsert_managed_ssh_config_text(hand_written, {"srv-a2": b1})
        self.assertIn("Host github.com", merged1)
        self.assertIn("HostName 192.168.10.12", merged1)
        self.assertIn("Port 2222", merged1)

        b2 = ssh_mesh.format_ssh_host_block("srv-a2", "192.168.10.99", port=22, user="ubuntu")
        merged2 = ssh_mesh.upsert_managed_ssh_config_text(merged1, {"srv-a2": b2})
        self.assertEqual(merged2.count("# BEGIN GNVITOP MANAGED: srv-a2"), 1)
        self.assertNotIn("192.168.10.12", merged2)
        self.assertIn("HostName 192.168.10.99", merged2)

        # Remote-to-remote probe + one-click provisioning flow
        cfg = {
            "monitor_local": False,
            "hosts": [
                {"alias": "srv-a1", "hostname": "100.64.0.1", "lan_ip": "192.168.10.11", "zone": "机房A", "user": "ubuntu", "port": 22, "enabled": True},
                {"alias": "srv-a2", "hostname": "100.64.0.2", "lan_ip": "192.168.10.12", "zone": "机房A", "user": "ubuntu", "port": 2222, "enabled": True},
            ],
            "agent_config": {"master_host": "srv-a1"},
        }
        state = {"authorized": "", "ssh_config": "Host custom\n    HostName 1.2.3.4\n"}

        def fake_ssh_exec(node, cmd, hosts_by_alias=None, timeout=20, stdin_data=None):
            alias = node["alias"]
            if "GNVRES|" in cmd:
                # Probe script running on srv-a1 targeting srv-a2
                if "ssh-ed25519 AAAAC3NzaTestKey" in state["authorized"] and "Host srv-a2" in state["ssh_config"]:
                    return 0, "GNVRES|0|alias_ok|ok\n", ""
                return 0, "GNVRES|0|fail|Permission denied (publickey,password).\n", ""
            if alias == "srv-a1" and "id_ed25519.pub" in cmd:
                return 0, "ssh-ed25519 AAAAC3NzaTestKey ubuntu@srv-a1\n", ""
            if alias == "srv-a2" and "authorized_keys" in cmd:
                state["authorized"] += (stdin_data or "")
                return 0, "", ""
            if alias == "srv-a1" and "cat ~/.ssh/config" in cmd:
                return 0, state["ssh_config"], ""
            if alias == "srv-a1" and "cat > ~/.ssh/config" in cmd:
                state["ssh_config"] = stdin_data or ""
                return 0, "", ""
            return 0, "", ""

        initial = ssh_mesh.probe_ssh_mesh(cfg, fake_ssh_exec, scope="master")
        self.assertEqual(initial["matrix"]["srv-a1"]["srv-a2"]["status"], "auth_needed")

        prov = ssh_mesh.provision_ssh_trust(
            cfg, [{"source": "srv-a1", "target": "srv-a2"}], fake_ssh_exec, sync_ssh_config=True
        )
        self.assertTrue(prov["ok"])
        self.assertIn("ssh-ed25519 AAAAC3NzaTestKey", state["authorized"])
        self.assertIn("Host custom", state["ssh_config"])
        self.assertIn("HostName 192.168.10.12", state["ssh_config"])
        self.assertEqual(prov["matrix_patch"]["srv-a1"]["srv-a2"]["status"], "alias_ok")

    def test_tailscale_ip_auto_detection_cross_zone_mesh_and_prompt_vars(self):
        # 1. Remote SYSTEM_CMD JSON carries auto-detected tailscale_ip
        parsed_sys = server._parse_system_output(json.dumps({
            "cpu": {"cores": 16, "usage_pct": 10.0},
            "tailscale_ip": "100.88.10.11",
        }))
        self.assertEqual(parsed_sys["tailscale_ip"], "100.88.10.11")

        # _enrich_host_result exposes auto_tailscale_ip and respects manual override
        raw = {"alias": "srv-a1", "hostname": "192.168.10.11", "status": "ok", "system": parsed_sys, "gpus": []}
        host_cfg = server._normalize_host_config({"alias": "srv-a1", "hostname": "192.168.10.11", "lan_ip": "192.168.10.11", "zone": "机房A"})
        enriched_auto = server._enrich_host_result(raw, host_cfg)
        self.assertEqual(enriched_auto["auto_tailscale_ip"], "100.88.10.11")
        self.assertEqual(enriched_auto["tailscale_ip"], "100.88.10.11")

        host_cfg_manual = dict(host_cfg, tailscale_ip="100.99.99.99")
        enriched_manual = server._enrich_host_result(raw, host_cfg_manual)
        self.assertEqual(enriched_manual["auto_tailscale_ip"], "100.88.10.11")
        self.assertEqual(enriched_manual["tailscale_ip"], "100.99.99.99")

        # 2. Cross-zone SSH mesh routes to tailscale_ip when hostname is a private LAN IP
        srv_b1 = {"alias": "srv-b1", "hostname": "100.88.20.11", "zone": "机房B"}
        srv_a1 = {"alias": "srv-a1", "hostname": "192.168.10.11", "lan_ip": "192.168.10.11", "tailscale_ip": "100.88.10.11", "zone": "机房A", "port": 22, "user": "alice"}
        conn_host, _, _, _ = ssh_mesh.resolve_target_for_source(srv_b1, srv_a1)
        self.assertEqual(conn_host, "100.88.10.11")

        # 3. Prompt builder displays Tailscale IP and supports {{tailscale_ip}}
        cfg = {
            "monitor_local": False,
            "hosts": [srv_a1],
            "agent_config": {
                "prompt_options": {
                    "style": "custom",
                    "doc_template": "{{hosts_section}}",
                    "host_template": "{{alias}} | ts={{tailscale_ip}}\n{{ssh_line}}",
                }
            },
        }
        md = prompt_builder.build_agent_prompt(cfg)
        self.assertIn("srv-a1 | ts=100.88.10.11", md)
        self.assertIn("Tailscale IP：`100.88.10.11`", md)


if __name__ == "__main__":
    unittest.main()
