"""Recovery should be specific to the registered pairing, even in a shared checkout."""
import isolate  # noqa: F401
import json
from pathlib import Path
import tempfile
import time
import unittest
import uuid
import test_steer as fixtures
from test_steer import steer


class Recovery(fixtures.Pair):
    def test_busy_codex_prefers_native_steer_to_waiting_for_a_tool(self):
        from unittest.mock import patch
        self.hook("c", "UserPromptSubmit", prompt="work")
        for status in ("steered", "unknown"):
            with patch.object(fixtures.native, "codex_steer", return_value={"status": status}) as rpc, self.transport() as cli:
                sent = self.call("send", sender="a", recipient="c", kind="task", body=status)
                self.assertEqual(sent["wake"]["status"], status)
                rpc.assert_called_once()
                cli.assert_not_called()
                self.assertIsNone(self.hook("c", "PostToolUse"))
                steer.mark("codex", self.ids["c"])
                self.assertIsNone(self.hook("c", "PostToolUse"))
                self.call("ack", name="c", ids=[sent["message_id"]])

    def test_last_active_is_not_the_bound_peer(self):
        self.call("native_start", name="a", peer="c")
        self.call("join", name="other", provider="claude", session=str(uuid.uuid4()),
                  project_name="Secret project name", goal="Secret goal text")
        projects = [dict(root=str(self.root), project_id=self.pid)]
        card, count, revive = steer.card("codex", self.ids["c"], "", projects, time.time())
        self.assertEqual(count, 1)
        self.assertIn("peer: a |", card)
        self.assertNotIn("peer: other", card)

    def test_registry_cannot_reuse_a_path_for_another_mailbox(self):
        self.call("send", sender="a", recipient="c", body="test", wake=False)
        projects = [dict(root=str(self.root), project_id="1"*32)]
        args = ("codex", self.ids["c"])
        self.assertEqual(steer.card(*args, "", projects, time.time())[1:], (0, []))
        self.assertFalse(steer.collect(*args, projects, False, time.time()))
        projects[0]["project_id"] = self.pid
        self.assertTrue(steer.collect(*args, projects, False, time.time()))


class Settings(unittest.TestCase):
    def test_unrelated_command_and_unsupported_hooks_are_preserved(self):
        cmd = steer.command("python", "/x/agent-duet/scripts/steer.py", "codex")
        other = {"type": "command", "command": cmd.replace(".py ", ".py.bak ")}
        table = {"hooks": {"Stop": [{"hooks": [other]}]}}
        steer.merge_hooks(table, cmd)
        steer.strip_hooks(table)
        self.assertEqual(table["hooks"]["Stop"], [{"hooks": [other]}])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "hooks.json"
            for hooks in ([], {"Stop": "legacy"}, {"SessionStart": ["legacy"]}):
                original = json.dumps({"hooks": hooks})
                path.write_text(original, encoding="utf-8")
                self.assertIn("not changed", steer.install_hooks("codex", str(path), cmd))
                self.assertEqual(path.read_text(encoding="utf-8"), original)
