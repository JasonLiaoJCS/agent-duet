"""Check delivery at real hook boundaries using temporary registered conversations."""
import isolate  # noqa: F401
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
import test_steer as fixture
from test_steer import steer, native, duet


class Notices(fixture.Pair):
    def test_turn_ends_during_proxy_probe(self):
        import codex_proxy
        self.hook("c", "UserPromptSubmit", prompt="work")
        def end(*args, **kw):
            self.hook("c", "Stop")
            return {"status": "unavailable", "reason": "no_active_turn"}
        with patch.object(codex_proxy, "steer", side_effect=end), self.transport() as queue, \
             patch.object(native, "preflight", return_value={"transport": ["codex"]}):
            m = self.call("send", sender="a", recipient="c", body="x", kind="task")
            self.assertEqual(m["wake"]["status"], "queued")
            queue.assert_called_once()

    def test_completed_header_for_unrelated_turn_cannot_force_queue(self):
        import codex_proxy
        self.hook("c", "UserPromptSubmit", prompt="work", turn_id="current")
        with patch.object(codex_proxy, "steer", return_value={"status": "unavailable", "ended_turn": "older"}), self.transport() as queue:
            m = self.call("send", sender="a", recipient="c", body="x", kind="task")
            self.assertEqual(m["wake"]["status"], "steering")
            queue.assert_not_called()

    def test_stop_during_claude_lookup_overrides_busy_snapshot(self):
        self.hook("a", "UserPromptSubmit", prompt="work")
        def lookup(*args):
            self.hook("a", "Stop")
            return "busy"
        with patch.object(native, "QUIET", -1), patch.object(native, "claude_status", side_effect=lookup), \
             patch.object(native, "preflight", return_value={"transport": ["claude"]}), \
             patch.object(native, "relay_claude", return_value={"status": "attempted"}) as relay:
            m = self.call("send", sender="c", recipient="a", body="x", kind="task")
            self.assertEqual(m["wake"]["status"], "attempted")
            relay.assert_called_once()

    def test_finish_clears_busy_only_for_last_project(self):
        self.hook("c", "UserPromptSubmit", prompt="work")
        self.call("finish", name="c", summary="done")
        self.assertEqual(steer.presence("codex", self.ids["c"])["state"], "idle")

    def test_alias_reuses_exact_bound_session(self):
        self.call("native_start", name="a", peer="c")
        self.call("join", name="alternate", provider="claude", session=self.ids["a"],
                  project_name="Secret project name", goal="Secret goal text")
        self.hook("a", "UserPromptSubmit", prompt="work")
        m = self.call("send", sender="c", recipient="alternate", body="x", kind="task")
        self.assertEqual(m["wake"]["status"], "steering")
        self.assertIn("duet_inbox", str(self.hook("a", "PostToolUse")))

    def test_paths_are_data_only_and_other_registrations_cannot_erase_mail(self):
        for i in range(13):
            steer.register("codex", self.ids["c"], self.root / ("extra %s" % i), "0" * 32, "c")
        self.call("send", sender="a", recipient="c", body="x", wake=False)
        card = str(self.hook("c", "SessionStart"))
        self.assertIn(self.pid, card)
        self.assertIn("duet_inbox", card)
        self.assertIn("action=lookup", card)
        self.assertNotIn(self.root.name, card)

    def test_linked_settings_keep_their_link(self):
        target, link = self.root / "target", self.root / "settings"
        target.write_bytes(b"{}")
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest("symlink unavailable")
        steer._save_config(link, {"test": True}, b"{}", None)
        self.assertTrue(link.is_symlink())
        self.assertEqual(json.loads(target.read_bytes()), {"test": True})

    def test_peer_read_during_cli_probe_prevents_a_wake(self):
        def read(*args):
            self.call("inbox", name="a")
            return {"transport": ["claude"]}
        with patch.object(native, "preflight", side_effect=read), patch.object(native, "relay_claude") as relay:
            m = self.call("send", sender="c", recipient="a", body="x", kind="task")
            relay.assert_not_called()
            self.assertEqual(m["wake"]["status"], "steered")

    def test_hook_wins_race_with_preflight(self):
        def announce(*args):
            self.assertIn("duet_inbox", str(self.hook("c", "UserPromptSubmit", prompt="work")))
            return {"transport": ["codex"]}
        with patch.object(native, "preflight", side_effect=announce), self.transport() as queue:
            m = self.call("send", sender="a", recipient="c", body="x", kind="task")
            queue.assert_not_called()
            self.assertEqual(m["wake"]["status"], "steered")

    def test_retry_that_arrives_by_hook_preserves_earlier_cost(self):
        self.hook("a", "UserPromptSubmit", prompt="work")
        m = self.call("send", sender="c", recipient="a", body="x", kind="task")
        _, _, db = duet.connect(self.root)
        self.addCleanup(db.close)
        with db:
            db.execute("UPDATE native_attempts SET state='not_sent',result=? WHERE message_id=?",
                       (json.dumps({"reported_cost_usd": 0.013}), m["message_id"]))
        self.call("native_wake", name="c", message_id=m["message_id"])
        self.assertIn("duet_inbox", str(self.hook("a", "PostToolUse")))
        row = db.execute("SELECT state,result FROM native_attempts WHERE message_id=?", (m["message_id"],)).fetchone()
        self.assertEqual(row["state"], "steered")
        self.assertEqual(json.loads(row["result"])["carried_cost_usd"], 0.013)

    def test_high_priority_jump_does_not_bury_older_mail(self):
        for i in range(2 * steer.MAX_INJECT + 1):
            kind = "message" if i == 0 else "task" if i % 2 == 0 else "cancel"
            self.call("send", sender="a", recipient="c", body=str(i), wake=False, kind=kind)
        pages = [self.hook("c", "PostToolUse") for _ in range(4)]
        self.assertIsNone(pages[-1])
        ids = [int(i) for page in pages for i in re.findall(r"#([0-9]+) ", str(page))]
        self.assertEqual(ids, [2, 4, 6, 8, 10, 3, 5, 7, 9, 11, 1])
        self.assertEqual(self.call("inbox", name="c", peek=True)["unread_before_fetch"], 11)

    def test_concurrent_stop_and_tool_hook_only_announce_once(self):
        self.hook("c", "UserPromptSubmit", prompt="working")
        self.call("send", sender="a", recipient="c", kind="task", body="check")
        with ThreadPoolExecutor(2) as pool:
            replies = list(pool.map(lambda event: self.hook("c", event), ("Stop", "PostToolUse")))
        self.assertEqual(sum("duet_inbox" in str(r) for r in replies), 1)
        self.assertIsNone(self.hook("c", "Stop"))

    def test_quoted_acknowledged_notice_cannot_take_over_a_user_request(self):
        m = self.call("send", sender="a", recipient="c", body="x", wake=False)["message_id"]
        _, _, db = duet.connect(self.root)
        with db:
            notice = native.notice(db.execute("SELECT * FROM project").fetchone(), self.root,
                                   db.execute("SELECT * FROM messages WHERE id=?", (m,)).fetchone())
        db.close()
        self.call("ack", name="c", ids=[m])
        for text in ("Explain this: " + notice, notice + " Continue my task."):
            self.assertNotIn("out of date", str(self.hook("c", "UserPromptSubmit", prompt=text)))
        self.assertNotIn("out of date", str(self.hook("a", "UserPromptSubmit", prompt=notice)))
        self.call("send", sender="a", recipient="c", body="new mail", wake=False)
        text = self.hook("c", "UserPromptSubmit", prompt=notice)
        self.assertIn("duet_inbox", str(text))
        self.assertNotIn("out of date", str(text))

    def test_interrupt_matches_the_current_turn_and_cannot_start_work(self):
        self.hook("c", "UserPromptSubmit", prompt="work", turn_id="current")
        for turn in (None, "older"):
            self.assertIsNone(self.hook("c", "Interrupt", turn_id=turn))
            self.assertEqual(steer.presence("codex", self.ids["c"])["state"], "busy")
        self.assertIsNone(self.hook("c", "Interrupt", turn_id="current"))
        self.assertEqual(steer.presence("codex", self.ids["c"])["state"], "idle")


class HookConfig(unittest.TestCase):
    def test_interrupt_is_opt_in_and_preserves_other_events(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, CODEX_HOME=home):
            path = str(Path(home) / "hooks.json")
            cmd = steer.command("python", "/x/agent-duet/scripts/steer.py", "codex")
            original = {"hooks": {"Stop": [{"hooks": []}], "Interrupt": [{"hooks": [{"command": "echo " + cmd}]}],
                                  "Other": []}}
            Path(path).write_text(json.dumps(original), encoding="utf8")
            steer.install_hooks("codex", path, cmd)
            def hooks():
                return json.loads(Path(path).read_text(encoding="utf8"))["hooks"]
            self.assertEqual(len(hooks()["Interrupt"]), 1)
            steer.configure_interrupt(True)
            steer.configure_interrupt(True)
            self.assertEqual(len(hooks()["Interrupt"]), 2)
            self.assertEqual(hooks()["Interrupt"][-1]["hooks"][0]["timeout"], 3)
            moved = cmd.replace("/x/", "/y/")
            steer.install_hooks("codex", path, moved)
            self.assertEqual(hooks()["Interrupt"][-1]["hooks"][0]["command"], moved)
            steer.configure_interrupt(False)
            self.assertEqual(hooks()["Interrupt"], original["hooks"]["Interrupt"])
            steer.remove_hooks(path)
            self.assertEqual(hooks(), original["hooks"])

    def test_concurrent_user_config_edit_is_not_lost(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "settings.json"
            path.write_text("{}", encoding="utf8")
            def another_edit(_):
                path.write_text('{"preference": true}', encoding="utf8")
            with self.assertRaisesRegex(OSError, "changed"):
                steer.install_hooks("claude", str(path), "example", backup=another_edit)
            self.assertEqual(json.loads(path.read_text(encoding="utf8")), {"preference": True})
