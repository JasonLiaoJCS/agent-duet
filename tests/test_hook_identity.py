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
    def test_live_upgrade_repairs_both_bound_routes_on_first_real_use(self):
        self.call("native_start", name="a", peer="c")
        for name, provider in (("a", "claude"), ("c", "codex")):
            steer.unregister(provider, self.ids[name], self.root)
        self.assertNotIn("hook_index_restored", self.call("inbox", name="c", peek=True))
        self.assertEqual(set(self.call("inbox", name="a")["hook_index_restored"]), {"a", "c"})
        self.assertNotIn("hook_index_restored", self.call("inbox", name="c"))
        self.hook("c", "UserPromptSubmit", prompt="work")
        self.call("send", sender="a", recipient="c", body="handoff", kind="task")
        self.assertIn("duet_inbox", str(self.hook("c", "PostToolUse")))

    def test_no_repair_for_paused_or_reused_project(self):
        self.call("native_start", name="a", peer="c")
        steer.unregister("claude", self.ids["a"], self.root)
        steer.register("codex", self.ids["c"], self.root, "0" * 32, "c")
        self.assertNotIn("hook_index_restored", self.call("inbox", name="a"))
        self.call("finish", name="a", pause_only=True)
        steer.unregister("codex", self.ids["c"], self.root)
        self.assertNotIn("hook_index_restored", self.call("inbox", name="a"))

    def test_open_wait_bypasses_queue_without_any_hooks(self):
        from concurrent.futures import ThreadPoolExecutor
        from unittest.mock import patch
        with ThreadPoolExecutor(max_workers=1) as pool, patch.object(fixtures.native, "preflight") as probe:
            waiting = pool.submit(self.call, "wait", name="c", seconds=8)
            _, _, db = fixtures.duet.connect(str(self.root))
            try:
                end = time.monotonic() + 5
                while not db.execute("SELECT 1 FROM inbox_waiters").fetchone() and time.monotonic() < end:
                    time.sleep(.05)
                result = self.call("send", sender="a", recipient="c", kind="task", body="check")
                self.assertEqual(result["wake"]["status"], "receiving")
                self.assertFalse(result["gui_woken"])
                self.assertEqual(waiting.result(timeout=10)["messages"][0]["body"], "check")
                self.assertFalse(db.execute("SELECT 1 FROM inbox_waiters").fetchone())
                self.assertTrue(self.call("inbox", name="a")["awaiting_peer"][0]["read_by_peer"])
                probe.assert_not_called()
            finally:
                db.close()

    def test_expired_wait_does_not_suppress_real_notification(self):
        _, _, db = fixtures.duet.connect(str(self.root))
        with db:
            db.execute("INSERT INTO inbox_waiters VALUES('dead','c',0)")
        db.close()
        self.hook("c", "UserPromptSubmit", prompt="work")
        result = self.call("send", sender="a", recipient="c", kind="task", body="check")
        self.assertEqual(result["wake"]["status"], "steering")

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
    def test_codex_review_is_read_only_and_specific(self):
        from unittest.mock import patch
        path = Path.cwd() / "hooks.json"
        cmd = steer.command("python", "/x/agent-duet/scripts/steer.py", "codex")
        rows = [dict(command=cmd, sourcePath=str(path), eventName=k, enabled=True, trustStatus="trusted")
                for k in steer.EVENTS]
        rows.append(dict(rows[0], command="echo unrelated", trustStatus="untrusted"))
        with patch.object(fixtures.duet, "_codex_catalog", return_value={"data": [{"hooks": rows}]}):
            self.assertTrue(fixtures.duet.codex_hook_review(path)["ready"])
            rows[0]["trustStatus"] = "modified"
            rows[1]["enabled"] = False
            review = fixtures.duet.codex_hook_review(path)
            self.assertFalse(review["ready"])
            self.assertEqual(review["events"]["SessionStart"], "modified")
            self.assertEqual(review["events"]["UserPromptSubmit"], "disabled")
        with patch.object(fixtures.duet, "_codex_catalog", side_effect=TimeoutError):
            self.assertIsNone(fixtures.duet.codex_hook_review(path)["ready"])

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
