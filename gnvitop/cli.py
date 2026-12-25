#!/usr/bin/env python3
"""CLI entry point for gnvitop."""

import argparse
import logging
import os
import signal
import socket
import webbrowser
import threading


def _kill_stale_gnvitop_windows(port):
    """Windows: find and kill a previous gnvitop holding the port via netstat."""
    import subprocess
    no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    try:
        result = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            capture_output=True, text=True, creationflags=no_win,
        )
        my_pid = os.getpid()
        for line in result.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 5 and parts[3] == "LISTENING" and parts[1].endswith(f":{port}"):
                pid = int(parts[4])
                if pid == my_pid or pid <= 0:
                    continue
                task = subprocess.run(
                    ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                    capture_output=True, text=True, creationflags=no_win,
                ).stdout.lower()
                if "python" in task or "gnvitop" in task:
                    os.kill(pid, signal.SIGTERM)
                    print(f"Killed previous gnvitop (PID {pid}) on port {port}", flush=True)
                    import time
                    time.sleep(0.5)
                return
    except Exception:
        pass


def _kill_stale_gnvitop(port):
    """If the port is occupied by a previous gnvitop process, kill it."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("0.0.0.0", port))
        sock.close()
        return  # Port is free
    except OSError:
        pass  # Port is in use

    if os.name == "nt":
        _kill_stale_gnvitop_windows(port)
        return

    # Find the PID holding the port (Linux only, via ss)
    try:
        import subprocess
        result = subprocess.run(
            ["ss", "-tlnp", f"sport = :{port}"],
            capture_output=True, text=True,
        )
        for line in result.stdout.splitlines():
            if f":{port}" in line and "gnvitop" in line:
                # Extract pid from pid=XXXX
                for part in line.split(","):
                    if part.startswith("pid="):
                        pid = int(part.split("=")[1])
                        os.kill(pid, signal.SIGTERM)
                        print(f"Killed previous gnvitop (PID {pid}) on port {port}")
                        import time
                        time.sleep(0.5)
                        return
    except Exception:
        pass


def _configure_stdio():
    """Ensure UTF-8 & line-buffered stdio when spawned by Windows tray shells."""
    import sys
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace", line_buffering=True)
            except Exception:
                pass


def _is_interactive_tty():
    import sys
    try:
        return bool(sys.stdin and sys.stdin.isatty() and sys.stdout and sys.stdout.isatty())
    except Exception:
        return False


def main():
    _configure_stdio()
    parser = argparse.ArgumentParser(
        prog="gnvitop",
        description="Global nvitop: web-based GPU monitoring dashboard for remote servers via SSH.",
    )
    parser.add_argument(
        "-p", "--port",
        type=int,
        default=5050,
        help="Port to run the server on (default: 5050)",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host to bind to (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not open browser automatically",
    )
    parser.add_argument(
        "--open-browser",
        action="store_true",
        help="Force opening browser on start even in background/non-TTY mode",
    )
    parser.add_argument(
        "--ssh-config",
        default=None,
        help="Path to SSH config used for initial/imported server entries (default: ~/.ssh/config)",
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help="Enable GPU history recording to CSV",
    )
    parser.add_argument(
        "--csv",
        default=None,
        metavar="PATH",
        help="CSV file path for GPU history (default: gnvitop_history.csv in the system temp dir, requires --history)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=600,
        metavar="SECONDS",
        help="Sampling interval for history recording in seconds (default: 600, requires --history)",
    )
    parser.add_argument(
        "--tui",
        action="store_true",
        help="Launch terminal UI (no browser, no web server)",
    )
    parser.add_argument(
        "--tui-refresh",
        type=int,
        default=30,
        metavar="SECONDS",
        help="TUI auto-refresh interval in seconds (default: 30)",
    )
    parser.add_argument(
        "--agent",
        action="store_true",
        help="Output GPU availability as JSON for agent use, then exit",
    )
    parser.add_argument(
        "--prompt",
        action="store_true",
        help="Generate and print the Agent cluster Markdown prompt, then exit",
    )
    parser.add_argument(
        "--preset",
        default=None,
        metavar="NAME",
        help="Task preset ID or name to use with --prompt",
    )
    parser.add_argument(
        "--output",
        default=None,
        metavar="PATH",
        help="Write generated prompt Markdown to PATH when used with --prompt",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Probe live SSH GPU specs before generating --prompt",
    )
    parser.add_argument(
        "--notify",
        nargs="+",
        metavar="TEXT",
        help='Send push notification via configured ntfy/Webhook: gnvitop --notify "标题" "正文"',
    )
    parser.add_argument(
        "-v", "--version",
        action="store_true",
        help="Show version and exit",
    )

    args = parser.parse_args()

    from . import __version__

    if args.version:
        print(f"gnvitop {__version__}")
        return

    if args.ssh_config:
        from . import server
        server.SSH_CONFIG_PATH = args.ssh_config

    # Send push notification via configured ntfy/webhook and exit
    if args.notify:
        import sys
        import time as _time
        from .server import load_config_payload, record_event_log
        from .notifier import send_notification
        cfg = load_config_payload()
        wh = cfg.get("webhook_config") or {}
        if len(args.notify) == 1:
            title, message = "gnvitop 通知", args.notify[0]
        else:
            title, message = args.notify[0], " ".join(args.notify[1:])
        host_name = socket.gethostname()
        ok, detail = send_notification(wh, title=title, message=message, event_type="cli", host=host_name)
        try:
            record_event_log([{
                "timestamp": _time.time(),
                "event_type": "cli",
                "alias": host_name,
                "severity": "info",
                "title": title,
                "message": message,
                "pushed": bool(ok),
            }])
        except Exception:
            pass
        if ok:
            print(f"通知已发送: {detail}")
            return
        print(f"通知发送失败: {detail}", file=sys.stderr)
        sys.exit(1)

    # Generate Agent cluster prompt Markdown and exit
    if args.prompt:
        if args.ssh_config:
            from . import server
            server.SSH_CONFIG_PATH = args.ssh_config
        from .server import load_config_payload, fetch_all_gpu_info
        from .prompt_builder import build_agent_prompt, write_agent_prompt_file
        cfg = load_config_payload()
        live_hosts = None
        if args.live:
            live_hosts = fetch_all_gpu_info()
        else:
            # Fast-path: try reading warm cache from a locally running gnvitop web server
            try:
                import json as _json
                import sys as _sys
                import urllib.request as _ureq
                from .server import RUNTIME_STATE_PATH
                probe_port = args.port
                user_passed_port = any(a in ("-p", "--port") or a.startswith("--port=") for a in _sys.argv[1:])
                if not user_passed_port and os.path.exists(RUNTIME_STATE_PATH):
                    try:
                        with open(RUNTIME_STATE_PATH, "r", encoding="utf-8") as rf:
                            probe_port = int((_json.load(rf) or {}).get("port") or probe_port)
                    except Exception:
                        pass
                with _ureq.urlopen(f"http://127.0.0.1:{probe_port}/api/gpus", timeout=0.8) as resp:
                    live_hosts = (_json.loads(resp.read().decode("utf-8")) or {}).get("hosts")
            except Exception:
                live_hosts = None
        if args.output:
            written = write_agent_prompt_file(cfg, live_hosts=live_hosts, preset_id=args.preset, target_path=args.output)
            print(f"已导出提示词至: {written}")
        else:
            import sys
            md = build_agent_prompt(cfg, live_hosts=live_hosts, preset_id=args.preset)
            try:
                sys.stdout.reconfigure(encoding="utf-8")
            except Exception:
                pass
            print(md, end="")
        return

    # Agent mode — fetch once, print JSON, exit
    if args.agent:
        if args.ssh_config:
            from . import server
            server.SSH_CONFIG_PATH = args.ssh_config
        import json
        from .server import fetch_all_gpu_info
        results = fetch_all_gpu_info()
        output = []
        for host in results:
            if host["status"] != "ok":
                output.append({
                    "host": host["alias"],
                    "status": host["status"],
                    "error": host.get("error"),
                    "gpus": [],
                })
                continue
            gpus = []
            for gpu in host["gpus"]:
                gpus.append({
                    "index": gpu["index"],
                    "name": gpu["name"],
                    "memory_total_mb": gpu["memory_total_mb"],
                    "memory_used_mb": gpu["memory_used_mb"],
                    "memory_free_mb": gpu["memory_free_mb"],
                    "gpu_utilization_pct": gpu["gpu_utilization_pct"],
                    "available": (
                        len(gpu.get("processes", [])) == 0
                        if gpu["gpu_utilization_pct"] is not None and gpu["gpu_utilization_pct"] < 0
                        # Unknown utilization ([N/A]): judge by memory alone.
                        else (gpu["gpu_utilization_pct"] is None or gpu["gpu_utilization_pct"] < 10)
                        and gpu["memory_used_mb"] < gpu["memory_total_mb"] * 0.1
                    ),
                })
            output.append({
                "host": host["alias"],
                "status": "ok",
                "gpus": gpus,
            })
        print(json.dumps(output, indent=2))
        return

    # TUI mode — skip Flask entirely
    if args.tui:
        if args.ssh_config:
            from . import server
            server.SSH_CONFIG_PATH = args.ssh_config
        from .tui import run_tui
        run_tui(ssh_config_path=args.ssh_config, refresh_interval=args.tui_refresh)
        return

    # Set custom SSH config path if provided
    if args.ssh_config:
        from . import server
        server.SSH_CONFIG_PATH = args.ssh_config

    # Kill stale gnvitop process if it's holding the port
    _kill_stale_gnvitop(args.port)

    from .server import (
        RUNTIME_STATE_PATH,
        app,
        _start_background_warmer,
        load_config_payload,
        tunnel_manager,
    )
    cfg_payload = load_config_payload()
    _start_background_warmer()
    tunnel_manager.sync(cfg_payload["hosts"])

    # Detect if running inside an SSH session
    is_ssh = bool(os.environ.get("SSH_CONNECTION") or os.environ.get("SSH_TTY"))

    # In SSH mode, auto-bind to 0.0.0.0 so the dashboard is network-accessible
    # (unless user explicitly set --host)
    host = args.host
    user_set_host = any(
        arg in ("--host",) or arg.startswith("--host=") for arg in os.sys.argv[1:]
    )
    if is_ssh and not user_set_host:
        host = "0.0.0.0"

    if is_ssh:
        # SSH_CONNECTION format: client_ip client_port server_ip server_port
        ssh_conn = os.environ.get("SSH_CONNECTION", "")
        parts = ssh_conn.split()
        server_ip = parts[2] if len(parts) >= 3 else "this_server_ip"
        display_url = f"http://{server_ip}:{args.port}"
        browser_url = display_url
    else:
        browser_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
        display_url = f"http://{browser_host}:{args.port}"
        browser_url = display_url

    # Persist active server port so `gnvitop --prompt` auto-discovers non-default ports (e.g. 18099)
    try:
        import json as _json
        os.makedirs(os.path.dirname(RUNTIME_STATE_PATH), exist_ok=True)
        with open(RUNTIME_STATE_PATH, "w", encoding="utf-8") as rf:
            _json.dump({"port": args.port, "host": host, "pid": os.getpid()}, rf)
    except OSError:
        pass

    # cmd.exe / piped tray shells may not render ANSI colors — only colorize on POSIX TTYs
    if os.name == "nt" or not _is_interactive_tty():
        print(f"gnvitop v{__version__} — {display_url}", flush=True)
    else:
        print(f"gnvitop v{__version__} — \033[1;36m{display_url}\033[0m", flush=True)
    print("Press Ctrl+C to stop.\n", flush=True)

    env_no_browser = str(os.environ.get("GNVITOP_NO_BROWSER") or "").strip().lower() in ("1", "true", "yes")
    if args.no_browser or env_no_browser or is_ssh:
        should_open_browser = False
    elif args.open_browser:
        should_open_browser = True
    else:
        # Suppress browser popups when disabled in UI config OR when spawned by a background tray shell (non-TTY)
        should_open_browser = bool(cfg_payload.get("open_browser", True)) and _is_interactive_tty()

    if should_open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(browser_url)).start()

    # Start history sampler (opt-in via --history)
    if args.history:
        from .db import init_db, set_csv_path, start_sampler
        from .server import fetch_all_gpu_info
        if args.csv:
            set_csv_path(args.csv)
        init_db()
        start_sampler(args.interval, fetch_all_gpu_info)

    # Suppress Flask/Werkzeug startup banner (we already printed our own)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)

    import click
    _original_echo = click.echo
    click.echo = lambda *a, **kw: None
    try:
        app.run(host=host, port=args.port, debug=False, threaded=True)
    finally:
        click.echo = _original_echo


if __name__ == "__main__":
    main()
