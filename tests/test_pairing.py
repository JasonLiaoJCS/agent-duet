import isolate  # noqa: F401
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'agent-duet/scripts'))
import duet


class PairingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        home = patch.dict(os.environ, AGENT_DUET_HOME=str(self.root / 'home'))
        home.start()
        self.addCleanup(home.stop)
        self.c = dict(code="0012", provider="codex", session=str(uuid.uuid4()), root=str(self.root))
        self.a = dict(code="0012", provider="claude", session=str(uuid.uuid4()))
        self.calls = []
        dispatch = duet.dispatch
        def record(op, args):
            if op == "native_wake":
                self.calls.append(args)
                return {"status": "queued"}
            return dispatch(op, args)
        wrapper = patch.object(duet, "dispatch", record)
        wrapper.start()
        self.addCleanup(wrapper.stop)

    def pair(self, args):
        duet.check_arguments("pair", args)
        return duet.dispatch("pair", args)

    def link(self):
        self.assertEqual(self.pair(self.c)["status"], "waiting")
        a = self.pair(self.a)
        self.assertEqual(a["status"], "paired")
        c = self.pair(self.c)
        self.base = {k: c[k] for k in ("root", "project_id")}
        self.assertEqual(a["peer"], c["name"])
        self.assertEqual(a["incoming_id"], c["outgoing_id"])
        self.assertFalse(a["verified"])
        return a, c

    def test_leading_zero_and_replay(self):
        self.assertEqual(self.pair(self.a | dict(code="12"))["status"], "waiting")
        a, c = self.link()
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0]["message_id"], c["incoming_id"])
        for args, peer in [(self.a, a), (self.c, c)]:
            self.assertEqual(self.pair(args)["incoming_id"], peer["incoming_id"])
            rows = duet.dispatch("inbox", dict(self.base, name=peer["name"]))["messages"]
            self.assertEqual([m["id"] for m in rows], [peer["incoming_id"]])
        self.assertEqual(len(self.calls), 1)

    def test_reusing_the_same_code_checks_live_pair_and_goal(self):
        a, c = self.link()
        duet.dispatch("set_goal", dict(self.base, name=c["name"], expected_goal=c["goal"], goal="Check the parser"))
        self.assertEqual(self.pair(self.c)["goal"], "Check the parser")
        duet.dispatch("native_stop", dict(self.base, name=c["name"]))
        for who in (self.a, self.c):
            with self.assertRaisesRegex(ValueError, "stopped"):
                self.pair(who)
        self.assertEqual(len(self.calls), 1)

    def test_a_reused_folder_does_not_accept_a_cached_match(self):
        self.link()
        state = self.root / ".agent-duet" / "state.sqlite3"
        state.rename(state.with_suffix(".bak"))
        with self.assertRaisesRegex(ValueError, "original mailbox"):
            self.pair(self.a)
        self.assertFalse(state.exists())

    def test_no_project_room_and_generated_code(self):
        one = self.pair(dict(provider="claude", session=self.a["session"]))
        self.assertRegex(one["code"], "^[0-9]{6}$")
        two = self.pair(dict(provider="codex", session=self.c["session"], code=one["code"]))
        self.assertTrue(two["mailbox_only"])
        self.assertEqual(len(self.calls), 1)

    def test_withdraw_code_and_recover_original_session(self):
        self.pair(self.a)
        with self.assertRaises(ValueError):
            self.pair(dict(self.c, action="cancel"))
        self.assertEqual(self.pair(dict(self.a, action="cancel"))["status"], "cancelled")
        a, c = self.link()
        query = dict(action="lookup", provider="codex", session=self.c["session"])
        found = self.pair(query)["projects"]
        self.assertEqual([x["peer"] for x in found], [a["name"]])
        self.assertEqual(found[0]["pending"], 1)
        duet.dispatch("native_stop", dict(self.base, name=c["name"]))
        self.assertEqual(self.pair(query)["projects"][0]["state"], "paused")
        self.assertFalse(self.pair(dict(query, session=str(uuid.uuid4())))["projects"])
        self.assertEqual(len(self.calls), 1)

    def test_concurrent_registration_no_worker_or_wake(self):
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(self.pair, [dict(args, wait_seconds=5) for args in (self.a, self.c)]))
        self.assertEqual(results[0]["project_id"], results[1]["project_id"])
        self.assertEqual(results[0]["incoming_id"], results[1]["outgoing_id"])
        self.assertEqual(self.calls, [])

    def test_collision_and_expiry(self):
        self.pair(self.c)
        for change in [dict(session=str(uuid.uuid4())), dict(code="１２"), dict(code=""), dict(session="title")]:
            with self.assertRaises(ValueError):
                self.pair(self.c | change)
        with self.assertRaises(ValueError):
            self.pair(self.a | dict(root=str(self.root.parent)))
        db = sqlite3.connect(duet.user_dir() / "pairs.sqlite3")
        with db:
            db.execute("UPDATE tickets SET expires=0")
        db.close()
        self.assertEqual(self.pair(self.a)["status"], "waiting")

    def test_no_hijack_and_no_resume(self):
        a, c = self.link()
        self.pair(dict(self.a, code="2", session=str(uuid.uuid4())))
        with self.assertRaisesRegex(ValueError, "Another pair"):
            self.pair(dict(self.c, code="2"))
        duet.dispatch("native_stop", dict(self.base, name=a["name"]))
        self.pair(dict(self.a, code="3"))
        with self.assertRaisesRegex(ValueError, "stopped"):
            self.pair(dict(self.c, code="3"))
        self.assertEqual(duet.dispatch("native_status", self.base)["run"]["state"], "paused")

    def test_handoff_distinguishes_resume_warning_from_receipt(self):
        a, c = self.link()
        db = sqlite3.connect(self.root / ".agent-duet/state.sqlite3")
        with db:
            db.execute("""INSERT INTO native_attempts SELECT id,?,'queued',started,? FROM native_run""",
                       (c["incoming_id"], '{"stderr":"could not resume thread PRIVATE"}'))
        db.close()
        def stats():
            return duet.dispatch("inbox", dict(self.base, name=a["name"], handoff=True, peek=True))["delivery_by_recipient"]["codex"]
        result = stats()
        self.assertEqual(result["open_unread"], 1)
        self.assertEqual(result["queue_resume_warnings"], 1)
        self.assertNotIn("PRIVATE", str(result))
        duet.dispatch("inbox", dict(self.base, name=c["name"]))
        result = stats()
        self.assertEqual(result["read_receipts"], 1)
        self.assertEqual(result["open_unread"], 0)

    def test_prioritize_unread_and_handoff(self):
        a, c = self.link()
        query = dict(self.base, name=a["name"], limit=1)
        duet.dispatch("inbox", query)
        duet.dispatch("checkpoint", dict(self.base, name=c["name"], summary="Found issue"))
        ids = []
        for kind in ("message", "task", "cancel"):
            ids.append(duet.dispatch("send", dict(self.base, sender=c["name"], recipient=a["name"],
                                                  kind=kind, body="message"))["message_id"])
        r = duet.dispatch("inbox", dict(query, handoff=True))
        self.assertEqual(r["messages"][0]["id"], ids[-1])
        self.assertEqual(r["latest_checkpoint"]["summary"], "Found issue")
        self.assertEqual(r["remaining"], 3)
        pages = []
        while "next_after_id" in r:
            r = duet.dispatch("inbox", dict(query, after_id=r["next_after_id"], peek=True))
            pages.extend(m["id"] for m in r["messages"])
        self.assertEqual(pages, [a["incoming_id"]] + ids)
