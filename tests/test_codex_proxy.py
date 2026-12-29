import isolate  # noqa: F401
import io
import json
import os
from pathlib import Path
import sys
import threading
import unittest
import uuid
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent-duet/scripts"))
import codex_proxy
import duet


class ProxyTests(unittest.TestCase):
    def setUp(self):
        self.thread = str(uuid.uuid4())
        self.turn = str(uuid.uuid4())

    def exchange(self, response, status="inProgress", allowed=True):
        replies = [{"id": 1, "result": {}}, {"method": "event"},
                   {"id": 2, "result": {"data": [{"id": self.turn, "status": status}]}},
                   {"id": 3, **response}]
        pipe = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(
            b"".join(json.dumps(r).encode() + b"\n" for r in replies)))
        r = codex_proxy._exchange(pipe, self.thread, "notice only", threading.Event(), lambda: allowed)
        return r["status"], [json.loads(line) for line in pipe.stdin.getvalue().splitlines()]

    def test_uses_current_turn_and_header_only(self):
        status, calls = self.exchange({"result": {"turnId": self.turn}})
        self.assertEqual(status, "steered")
        self.assertEqual([c["method"] for c in calls], ["initialize", "initialized", "thread/turns/list", "turn/steer"])
        self.assertEqual(calls[2]["params"]["itemsView"], "notLoaded")
        self.assertEqual(calls[3]["params"], dict(threadId=self.thread, expectedTurnId=self.turn,
                                                 input=[{"type": "text", "text": "notice only"}]))

    def test_persisted_interrupted_header_does_not_override_live_confirmation(self):
        status, _ = self.exchange({"result": {"turnId": self.turn}}, status="interrupted")
        self.assertEqual(status, "steered")

    def test_no_turn_or_stopped(self):
        for kwargs, expected in [({"status": "completed"}, "unavailable"), ({"allowed": False}, "not_sent")]:
            status, calls = self.exchange({}, **kwargs)
            self.assertEqual(status, expected)
            self.assertEqual(len(calls), 3)

    def test_race_vs_uncertain_result(self):
        self.assertEqual(self.exchange({"error": {"message": "no active turn"}})[0], "unavailable")
        self.assertEqual(self.exchange({"result": {"turnId": "different"}})[0], "unknown")
        self.assertEqual(self.exchange({"error": {"message": "transport failed"}})[0], "unknown")

    def test_disconnect_before_and_after_write_and_cleanup(self):
        # A subprocess double tests the actual pipe protocol and watchdog without a real daemon.
        for mode, expected in [("idle", "unavailable"), ("dropped", "unknown"), ("accepted", "steered")]:
            script = """
import json, sys
for line in sys.stdin:
    q = json.loads(line)
    if "id" not in q: continue
    if q["id"] == 1 and sys.argv[1] == "idle": break
    if q["id"] == 3 and sys.argv[1] == "dropped": break
    print(json.dumps(dict(id=q["id"],result={1:{},2:{"data":[{"id":"abc","status":"inProgress"}]},
                                            3:{"turnId":"abc"}}[q["id"]])),flush=True)
"""
            processes = []
            launch = duet.popen
            def start(*a, **kw):
                processes.append(launch(*a, **kw))
                return processes[-1]
            with patch.dict(os.environ, AGENT_DUET_CODEX_SOCKET="mock"), \
                    patch.object(duet, "cli", return_value=[sys.executable, "-c", script, mode]), \
                    patch.object(duet, "popen", side_effect=start):
                result = codex_proxy.steer(duet, Path.cwd(), self.thread, "notice")
            self.assertEqual(result["status"], expected)
            self.assertIsNotNone(processes[0].poll())
