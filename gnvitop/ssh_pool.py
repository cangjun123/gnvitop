"""Persistent SSH connection pool, Windows native SSH fallback pipe, and reverse port tunnels."""

import logging
import os
import socket
import subprocess
import sys
import threading
import time
import warnings

warnings.filterwarnings("ignore", message=r".*has been moved to cryptography\.hazmat\.decrepit")
import paramiko

from .config import DEFAULT_TUNNEL_PORT

logging.getLogger("paramiko").setLevel(logging.CRITICAL + 1)

_WIN_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
SSH_CONNECT_TIMEOUT = 12
SSH_TIMEOUT = 45


def _win_ssh_exe():
    """Locate Windows' built-in OpenSSH binary, if present."""
    path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "OpenSSH", "ssh.exe")
    return path if os.path.isfile(path) else None


class _NativeSshPipe:
    """Adapter that lets paramiko run over a native `ssh -W host:port` pipe."""

    def __init__(self, ssh_exe, hostname, port, user, identity_file, password):
        self._closed = False
        self._askpass_path = None
        env = dict(os.environ)
        if password:
            import tempfile
            fd, self._askpass_path = tempfile.mkstemp(suffix=".bat", prefix="gnvitop_askpass_")
            with os.fdopen(fd, "w") as f:
                f.write("@echo " + password.replace("\n", "") + "\r\n")
            env["SSH_ASKPASS"] = self._askpass_path
            env["SSH_ASKPASS_REQUIRE"] = "force"
            env["DISPLAY"] = "gnvitop"
        cmd = [ssh_exe, "-o", "StrictHostKeyChecking=no", "-o", f"ConnectTimeout={SSH_CONNECT_TIMEOUT}"]
        if password:
            cmd += ["-o", "NumberOfPasswordPrompts=1", "-o", "PreferredAuthentications=password,keyboard-interactive"]
        else:
            cmd += ["-o", "BatchMode=yes"]
        if identity_file:
            cmd += ["-i", identity_file]
        if user:
            cmd += ["-l", user]
        cmd += ["-W", f"{hostname}:{port}", hostname]
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, env=env, creationflags=_WIN_NO_WINDOW
        )

    def send(self, data):
        self.proc.stdin.write(data)
        self.proc.stdin.flush()
        return len(data)

    def recv(self, n):
        data = self.proc.stdout.read1(n)
        if not data:
            raise EOFError("native ssh pipe closed")
        return data

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            self.proc.terminate()
        except Exception:
            pass
        if self._askpass_path:
            try:
                os.remove(self._askpass_path)
            except OSError:
                pass

    def settimeout(self, *args):
        pass

    def setblocking(self, *args):
        pass


def _make_ssh_client(hostname, port, user, identity_file, password=None, sock=None):
    """Create and connect a paramiko SSHClient."""
    def _connect(sock_to_use):
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        kwargs = {
            "hostname": hostname,
            "port": port,
            "username": user,
            "timeout": SSH_CONNECT_TIMEOUT,
            "banner_timeout": 20,
            "auth_timeout": 20,
            "allow_agent": True,
            "look_for_keys": True,
        }
        if identity_file:
            kwargs["key_filename"] = identity_file
        if password:
            kwargs["password"] = password
            kwargs["look_for_keys"] = False
            kwargs["allow_agent"] = False
        if sock_to_use is not None:
            kwargs["sock"] = sock_to_use
        client.connect(**kwargs)
        return client

    if sock is not None:
        return _connect(sock)

    try:
        return _connect(None)
    except paramiko.AuthenticationException:
        raise
    except (paramiko.SSHException, EOFError, OSError) as original_error:
        unrecoverable_tcp = isinstance(
            original_error, (TimeoutError, socket.timeout, ConnectionRefusedError, socket.gaierror)
        )
        if os.name == "nt" and not unrecoverable_tcp:
            ssh_exe = _win_ssh_exe()
            if ssh_exe:
                pipe = None
                try:
                    pipe = _NativeSshPipe(ssh_exe, hostname, port, user, identity_file, password)
                    return _connect(pipe)
                except paramiko.AuthenticationException as fallback_error:
                    if pipe is not None:
                        pipe.close()
                    raise fallback_error
                except Exception:
                    if pipe is not None:
                        pipe.close()
        raise original_error


def _resolve_jump_info(host_info, hosts_by_alias):
    proxy_alias = host_info.get("proxy_jump")
    if not proxy_alias:
        return None
    return (hosts_by_alias or {}).get(proxy_alias) or {
        "alias": proxy_alias,
        "hostname": proxy_alias,
        "user": None,
        "port": 22,
        "identity_file": None,
        "password": None,
    }


def _pool_conn_key(host_info, hosts_by_alias=None):
    jump = _resolve_jump_info(host_info, hosts_by_alias)
    jump_sig = None
    if jump:
        jump_sig = (
            jump.get("hostname") or jump.get("alias"),
            jump.get("port", 22),
            jump.get("user"),
            jump.get("identity_file"),
            jump.get("password"),
        )
    return (
        host_info.get("alias"),
        host_info.get("hostname") or host_info.get("alias"),
        host_info.get("port", 22),
        host_info.get("user"),
        host_info.get("identity_file"),
        host_info.get("password"),
        host_info.get("proxy_command"),
        jump_sig,
    )


def _open_host_ssh_session(host_info, hosts_by_alias=None):
    """Open (client, jump_client) for host_info with keepalive enabled."""
    alias = host_info["alias"]
    hostname = host_info.get("hostname") or alias
    port = host_info.get("port", 22)
    user = host_info.get("user")
    jump_client = None
    sock = None
    try:
        jump_info = _resolve_jump_info(host_info, hosts_by_alias)
        proxy_cmd = host_info.get("proxy_command")
        if jump_info:
            jump_host = jump_info.get("hostname") or jump_info["alias"]
            jump_client = _make_ssh_client(
                jump_host,
                jump_info.get("port", 22),
                jump_info.get("user"),
                jump_info.get("identity_file"),
                jump_info.get("password"),
            )
            jt = jump_client.get_transport()
            if jt is not None:
                jt.set_keepalive(25)
                sock = jt.open_channel("direct-tcpip", (hostname, port), ("", 0))
        elif proxy_cmd:
            cmd = proxy_cmd.replace("%h", hostname).replace("%p", str(port))
            sock = paramiko.ProxyCommand(cmd)

        client = _make_ssh_client(
            hostname, port, user, host_info.get("identity_file"),
            host_info.get("password"), sock=sock,
        )
        tr = client.get_transport()
        if tr is not None:
            tr.set_keepalive(25)
        return client, jump_client
    except Exception:
        if jump_client is not None:
            try:
                jump_client.close()
            except Exception:
                pass
        raise


def _close_ssh_pair(client, jump_client):
    for c in (client, jump_client):
        if c is not None:
            try:
                c.close()
            except Exception:
                pass


def _is_ssh_pair_alive(client, jump_client):
    if client is None:
        return False
    tr = client.get_transport()
    if tr is None or not tr.is_active():
        return False
    if jump_client is not None:
        jt = jump_client.get_transport()
        if jt is None or not jt.is_active():
            return False
    return True


class SshConnectionPool:
    """Thread-safe persistent SSH connection pool with non-blocking prune & auto-reconnect."""

    def __init__(self, session_opener=None):
        self._map_lock = threading.Lock()
        self._entries = {}
        self._session_opener = session_opener

    def _open_session(self, host_info, hosts_by_alias=None):
        if self._session_opener is not None:
            return self._session_opener(host_info, hosts_by_alias)
        srv = sys.modules.get("gnvitop.server")
        opener = getattr(srv, "_open_host_ssh_session", None) if srv is not None else None
        if callable(opener):
            return opener(host_info, hosts_by_alias)
        return _open_host_ssh_session(host_info, hosts_by_alias)

    def _get_entry(self, alias):
        with self._map_lock:
            entry = self._entries.get(alias)
            if entry is None or entry.get("disposed"):
                entry = {
                    "lock": threading.Lock(),
                    "key": None,
                    "client": None,
                    "jump_client": None,
                    "last_used": 0.0,
                    "disposed": False,
                }
                self._entries[alias] = entry
            return entry

    def exec_command(self, host_info, command, hosts_by_alias=None, timeout=SSH_TIMEOUT, stdin_data=None, use_pool=True):
        """Execute remote shell command and return (exit_code, stdout_str, stderr_str)."""
        if not use_pool:
            client, jump_client = self._open_session(host_info, hosts_by_alias)
            try:
                stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
                if stdin_data is not None:
                    stdin.write(stdin_data)
                    stdin.flush()
                    stdin.channel.shutdown_write()
                out = stdout.read().decode("utf-8", errors="replace")
                err = stderr.read().decode("utf-8", errors="replace")
                rc = stdout.channel.recv_exit_status()
                return rc, out, err
            finally:
                _close_ssh_pair(client, jump_client)

        alias = host_info["alias"]
        wanted_key = _pool_conn_key(host_info, hosts_by_alias)
        entry = self._get_entry(alias)

        with entry["lock"]:
            if entry["disposed"]:
                return self.exec_command(
                    host_info, command, hosts_by_alias=hosts_by_alias,
                    timeout=timeout, stdin_data=stdin_data, use_pool=use_pool,
                )
            try:
                reused = False
                if entry["key"] == wanted_key and _is_ssh_pair_alive(entry["client"], entry["jump_client"]):
                    reused = True
                else:
                    _close_ssh_pair(entry["client"], entry["jump_client"])
                    entry["client"], entry["jump_client"] = None, None
                    entry["key"] = wanted_key
                    entry["client"], entry["jump_client"] = self._open_session(host_info, hosts_by_alias)

                try:
                    stdin, stdout, stderr = entry["client"].exec_command(command, timeout=timeout)
                    if stdin_data is not None:
                        stdin.write(stdin_data)
                        stdin.flush()
                        stdin.channel.shutdown_write()
                    out = stdout.read().decode("utf-8", errors="replace")
                    err = stderr.read().decode("utf-8", errors="replace")
                    rc = stdout.channel.recv_exit_status()
                    entry["last_used"] = time.time()
                    return rc, out, err
                except (paramiko.SSHException, EOFError, OSError):
                    _close_ssh_pair(entry["client"], entry["jump_client"])
                    entry["client"], entry["jump_client"] = None, None
                    if not reused or entry["disposed"]:
                        raise
                    entry["key"] = wanted_key
                    entry["client"], entry["jump_client"] = self._open_session(host_info, hosts_by_alias)
                    stdin, stdout, stderr = entry["client"].exec_command(command, timeout=timeout)
                    if stdin_data is not None:
                        stdin.write(stdin_data)
                        stdin.flush()
                        stdin.channel.shutdown_write()
                    out = stdout.read().decode("utf-8", errors="replace")
                    err = stderr.read().decode("utf-8", errors="replace")
                    rc = stdout.channel.recv_exit_status()
                    entry["last_used"] = time.time()
                    return rc, out, err
            finally:
                if entry["disposed"]:
                    c, jc = entry["client"], entry["jump_client"]
                    entry["client"], entry["jump_client"] = None, None
                    _close_ssh_pair(c, jc)

    def prune(self, active_hosts, wait_close=False):
        """Detach and close pooled sessions for removed/changed hosts without blocking HTTP callers."""
        hosts_by_alias = {h["alias"]: h for h in active_hosts if h.get("alias")}
        valid_keys = {
            h["alias"]: _pool_conn_key(h, hosts_by_alias)
            for h in active_hosts
            if h.get("alias") and h.get("enabled", True)
        }
        to_close_pairs = []
        with self._map_lock:
            for alias, entry in list(self._entries.items()):
                if alias not in valid_keys or (entry["key"] is not None and entry["key"] != valid_keys[alias]):
                    self._entries.pop(alias, None)
                    entry["disposed"] = True
                    if entry["lock"].acquire(blocking=False):
                        try:
                            c, jc = entry["client"], entry["jump_client"]
                            entry["client"], entry["jump_client"] = None, None
                            if c is not None or jc is not None:
                                to_close_pairs.append((c, jc))
                        finally:
                            entry["lock"].release()

        if to_close_pairs:
            def _close_all():
                for c, jc in to_close_pairs:
                    _close_ssh_pair(c, jc)
            if wait_close:
                _close_all()
            else:
                threading.Thread(target=_close_all, daemon=True).start()


def _tunnel_signature(host):
    return (
        host.get("hostname") or host.get("alias"),
        host.get("port", 22),
        host.get("user"),
        host.get("tunnel_port") or DEFAULT_TUNNEL_PORT,
        host.get("identity_file"),
        bool(host.get("password")),
    )


def _bridge_channel(chan, target):
    try:
        sock = socket.create_connection(target, timeout=15)
    except OSError:
        try:
            chan.close()
        except Exception:
            pass
        return

    def relay(src, dst):
        try:
            while True:
                data = src.recv(4096)
                if not data:
                    break
                dst.sendall(data)
        except Exception:
            pass
        finally:
            try:
                dst.shutdown(socket.SHUT_WR)
            except Exception:
                pass

    def wait_and_close():
        for t in threads:
            t.join()
        try:
            chan.close()
        except Exception:
            pass
        try:
            sock.close()
        except Exception:
            pass

    threads = [
        threading.Thread(target=relay, args=(chan, sock), daemon=True),
        threading.Thread(target=relay, args=(sock, chan), daemon=True),
    ]
    for t in threads:
        t.start()
    threading.Thread(target=wait_and_close, daemon=True).start()


class TunnelManager:
    """Maintains persistent reverse SSH tunnels (server:port -> local:port)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._tunnels = {}

    def sync(self, hosts):
        wanted = {}
        for h in hosts:
            if h.get("enabled", True) and h.get("tunnel_enabled"):
                wanted[h["alias"]] = h
        with self._lock:
            for alias, state in list(self._tunnels.items()):
                host = wanted.get(alias)
                if host is None or state["signature"] != _tunnel_signature(host):
                    self._stop_locked(alias)
            for alias, host in wanted.items():
                if alias not in self._tunnels:
                    state = {
                        "host": dict(host),
                        "signature": _tunnel_signature(host),
                        "stop": threading.Event(),
                        "client": None,
                        "thread": None,
                        "status": "starting",
                        "error": None,
                    }
                    state["thread"] = threading.Thread(target=self._run, args=(state,), daemon=True)
                    self._tunnels[alias] = state
                    state["thread"].start()

    def _stop_locked(self, alias):
        state = self._tunnels.pop(alias)
        state["stop"].set()
        client = state.get("client")
        if client is not None:
            threading.Thread(target=_close_ssh_pair, args=(client, None), daemon=True).start()

    def _run(self, state):
        backoff = 5
        while not state["stop"].is_set():
            host = state["host"]
            port = host.get("tunnel_port") or DEFAULT_TUNNEL_PORT
            client = None
            try:
                client = _make_ssh_client(
                    host.get("hostname") or host.get("alias"),
                    host.get("port", 22),
                    host.get("user"),
                    host.get("identity_file"),
                    host.get("password"),
                )
                state["client"] = client
                transport = client.get_transport()
                transport.set_keepalive(30)
                transport.request_port_forward("127.0.0.1", port)
                state["status"] = "running"
                state["error"] = None
                while not state["stop"].is_set() and transport.is_active():
                    chan = transport.accept(1.0)
                    if chan is None:
                        continue
                    threading.Thread(
                        target=_bridge_channel,
                        args=(chan, ("127.0.0.1", port)),
                        daemon=True,
                    ).start()
                if not state["stop"].is_set():
                    state["status"] = "reconnecting"
                    state["error"] = "连接断开"
            except Exception as e:
                state["status"] = "reconnecting"
                state["error"] = f"{type(e).__name__}: {e}"
                if "forwarding request denied" in str(e):
                    state["error"] += f"（端口 {port} 可能已被占用，例如手动开启的 SSH 会话）"
            finally:
                state["client"] = None
                if client is not None:
                    try:
                        transport = client.get_transport()
                        if transport is not None:
                            transport.cancel_port_forward("127.0.0.1", port)
                    except Exception:
                        pass
                    try:
                        client.close()
                    except Exception:
                        pass
            if state["stop"].wait(backoff):
                break
            backoff = min(backoff * 2, 60)
        state["status"] = "stopped"

    def statuses(self):
        with self._lock:
            return {
                alias: {
                    "status": st["status"],
                    "port": st["host"].get("tunnel_port") or DEFAULT_TUNNEL_PORT,
                    "error": st["error"],
                }
                for alias, st in self._tunnels.items()
            }
