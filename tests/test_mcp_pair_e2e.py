"""Exercise the real MCP stdio and hook entry points on an isolated local mailbox."""
import isolate  # noqa: F401
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid

SCRIPTS = Path(__file__).resolve().parents[1] / "agent-duet/scripts"


class EndToEnd(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name).resolve() / "專案 #1"
        self.root.mkdir()
        self.env = dict(os.environ, AGENT_DUET_HOME=str(self.root.parent / "shared"))
        self.sessions = {p: str(uuid.uuid4()) for p in ("codex", "claude")}

    def command(self, script, *args, payload):
        return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / script), *args],
                              env=self.env, cwd=self.root, input=payload, capture_output=True,
                              text=True, encoding="utf8", timeout=25, check=True,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()

    def call(self, op, **args):
        requests = [dict(jsonrpc="2.0", id=1, method="initialize", params={}),
                    dict(jsonrpc="2.0", id=2, method="tools/call", params=dict(name="duet_"+op, arguments=args))]
        lines = self.command("duet.py", "mcp", payload="".join(json.dumps(r)+"\n" for r in requests))
        response = json.loads(lines.splitlines()[-1])["result"]
        self.assertFalse(response.get("isError"), response)
        return json.loads(response["content"][0]["text"])

    def hook(self, vendor, event):
        payload = dict(session_id=self.sessions[vendor], hook_event_name=event, cwd=str(self.root),
                       prompt="開配 0042")
        return self.command("steer.py", "hook", vendor, payload=json.dumps(payload))

    def test_two_clients_reopen_and_steer_both_ways(self):
        def pair(vendor):
            return self.call("pair", provider=vendor, session=self.sessions[vendor], code="0042", wait_seconds=8,
                             **({"root": str(self.root)} if vendor == "codex" else {}))
        with ThreadPoolExecutor(max_workers=2) as pool:
            c, a = pool.map(pair, self.sessions)
        self.assertEqual(c["peer"], a["name"])
        self.assertEqual(c["project_id"], a["project_id"])
        project = {key: c[key] for key in ("root", "project_id")}
        for vendor, side in (("codex", c), ("claude", a)):
            self.call("ack", **project, name=side["name"], ids=[side["incoming_id"]])
            self.hook(vendor, "UserPromptSubmit")
        for vendor, side in (("codex", c), ("claude", a)):
            result = self.call("send", **project, sender=side["peer"], recipient=side["name"],
                               body="TEST_ONLY_不要注入提示", kind="task", dedupe="one")
            self.assertEqual(result["wake"]["status"], "steering")
            notice = self.hook(vendor, "PostToolUse")
            self.assertIn("duet_inbox", notice)
            self.assertNotIn("TEST_ONLY", notice)
            self.assertFalse(self.hook(vendor, "PostToolUse"))
            query = dict(provider=vendor, session=self.sessions[vendor], action="lookup")
            recovered = self.call("pair", **query)["projects"][0]
            self.assertEqual(recovered["unread"], 1)
            self.assertEqual(recovered["peer"], side["peer"])
            inbox = self.call("inbox", root=project["root"], name=side["name"], handoff=True)
            self.assertEqual([m["body"] for m in inbox["messages"]], ["TEST_ONLY_不要注入提示"])
            self.call("ack", **project, name=side["name"], ids=[result["message_id"]])
        self.assertFalse(self.call("finish", **project, name=c["name"], summary="test")["still_running"])
