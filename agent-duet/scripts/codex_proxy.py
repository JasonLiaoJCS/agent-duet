"""Steer a loaded turn via the local Codex app-server proxy, without resuming it."""
from pathlib import Path
import json
import os
import subprocess
import threading
import uuid


def _result(status, **info):
    return dict(status=status, transport="turn/steer", processed_by_recipient=False, **info)


def _exchange(proc, thread, text, pending, allowed):
    def write(request):
        proc.stdin.write(json.dumps(request).encode() + b"\n")
        proc.stdin.flush()

    def call(number, method, params):
        write({"id": number, "method": method, "params": params})
        for _ in range(128):
            line = proc.stdout.readline(1024 * 1024)
            if not line or not line.endswith(b"\n"):
                raise EOFError
            reply = json.loads(line)
            if reply.get("id") == number and "method" not in reply:
                return reply
        raise ValueError("No matching RPC response")

    hello = call(1, "initialize", {"clientInfo": {"name": "agent_duet", "version": "1"}})
    if "result" not in hello:
        return _result("unavailable", reason="unsupported_proxy")
    write({"method": "initialized"})
    return _steer_loaded(call, thread, text, pending, allowed)


def _steer_loaded(call, thread, text, pending, allowed):
    # A single header avoids fetching hundreds of MB of past messages. No
    # thread/resume or turn/start: an unrelated daemon must never take ownership.
    page = call(2, "thread/turns/list", dict(threadId=thread, limit=1,
                                            itemsView="notLoaded", sortDirection="desc"))
    rows = page.get("result", {}).get("data", [])
    # Codex 0.180 can report the newest header as "interrupted" while the
    # live server still accepts steering for that exact id. The server checks
    # expectedTurnId atomically, even when a new turn has just taken over.
    if len(rows) != 1 or rows[0].get("status") not in ("inProgress", "interrupted"):
        if len(rows) == 1 and rows[0].get("status") in ("completed", "failed"):
            return _result("unavailable", reason="no_active_turn", ended_turn=rows[0].get("id"))
        return _result("unavailable", reason="no_active_turn")
    turn = rows[0].get("id")
    if not isinstance(turn, str) or not turn:
        return _result("unavailable", reason="missing_turn_id")
    if not allowed():
        return _result("not_sent", reason="stopped_or_read", sent=False)
    pending.set()  # After this point a lost response must never cause a second notification.
    reply = call(3, "turn/steer", dict(threadId=thread, expectedTurnId=turn,
                                       input=[{"type": "text", "text": text}]))
    if reply.get("result", {}).get("turnId") == turn:
        return _result("steered", turn_id=turn, sent=True)
    error = reply.get("error", {})
    if error.get("code") in (-32601, -32602) or any(
            phrase in str(error.get("message", "")).lower()
            for phrase in ("no active turn", "not loaded", "turn id mismatch", "not running", "not found", "expected active turn")):
        return _result("unavailable", reason="steer_rejected")
    return _result("unknown", reason="unconfirmed_steer")


def steer(d, root, session, text, allowed=lambda: True, timeout=4):
    """Only 'unavailable' permits fallback. The caller owns the wake reservation."""
    thread = str(uuid.UUID(session))
    socket = os.getenv("AGENT_DUET_CODEX_SOCKET")
    default = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    if not socket and not (default / "app-server-control" / "app-server-control.sock").exists():
        return _result("unavailable", reason="no_local_socket")
    pending = threading.Event()
    done = threading.Event()
    try:
        args = d.cli("codex") + ["app-server", "proxy"]
        if socket:
            args.extend(["--sock", socket])
        proc = d.popen(args, cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except (OSError, RuntimeError):
        return _result("unavailable", reason="proxy_unavailable")

    def watchdog():
        if not done.wait(timeout) and proc.poll() is None:
            d.kill_tree(proc)

    timer = threading.Thread(target=watchdog, daemon=True)
    timer.start()
    try:
        return _exchange(proc, thread, text, pending, allowed)
    except (OSError, EOFError, ValueError, TypeError, KeyError, AttributeError):
        return _result("unknown" if pending.is_set() else "unavailable", reason="proxy_disconnected")
    finally:
        done.set()
        timer.join()
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=.3)
        except subprocess.TimeoutExpired:
            d.kill_tree(proc)
        proc.stdout.close()
