"""Regression coverage for stalled check-ins, ownership and interrupted runs."""
import isolate  # noqa: F401
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'agent-duet/scripts'))
from test_schedule import Case
import autopilot
import duet
import native
import schedule


class Recovery(Case):
    def test_watch_remembers_undelivered_changes(self):
        log = self.root / "run.log"
        log.write_text("one", encoding="utf8")
        self.call("schedule", name="a", mode="custom", pattern="codex:30", watch="run.log")
        log.write_text("two!", encoding="utf8")
        with patch.object(native, "operate", return_value={"status": "cooldown"}):
            self.assertIn("mailbox only", self.fire(30)["result"])
        self.assertEqual(self.fire(30)["result"], "woken: queued")
        self.assertIn("could not be sent", self.mail("c")[-1]["body"])
        self.assertIn("nothing changed", self.fire(30)["result"])

    def test_one_early_relief_check_only_on_explicit_non_delivery(self):
        self.call("schedule", name="a", preset="alternate")
        with patch.object(native, "operate", return_value={"status":"not_sent"}):
            self.fire(60)
            plan = self.data()
            self.assertEqual(plan["next_who"], "claude")
            self.assertEqual(plan["next_due"], self.clock[0]+600)
            self.fire(10)
            self.assertEqual(self.data()["next_due"], self.clock[0]+3600)
        with patch.object(native, "operate", return_value={"status":"unknown"}):
            self.fire(60)
            self.assertEqual(self.data()["next_due"], self.clock[0]+3600)

    def test_recovery_honors_read_receipts_and_strict_scale(self):
        self.call("schedule", name="a", mode="adaptive", first_who="codex", around_minutes=60, strict=True)
        with patch.object(native, "operate", return_value={"status":"not_sent"}):
            self.fire(45)
            self.assertEqual(self.data()["next_due"], self.clock[0]+1800)
        self.call("inbox", name="c")
        self.assertIn("already picked up", self.fire(30)["result"])

    def test_stop_retires_stale_tasks_preserving_user_mail(self):
        self.call("schedule", name="a")
        self.fire(60)
        self.assertEqual(self.call("schedule_status")["recent"][-1]["receipt"], "unread")
        self.call("send", sender="a", recipient="c", body="pending work")
        self.call("schedule", name="a", mode="off")
        self.assertEqual([m["body"] for m in self.call("inbox", name="c")["messages"]], ["pending work"])

    def test_overlapping_globs_are_counted_only_once(self):
        (self.root / "f.txt").write_text("x", encoding="utf8")
        self.assertEqual(schedule.scan(self.root, ["*.txt", "f.txt"])[1:], (1, False))

    def test_schedule_cannot_be_resurrected_during_scan(self):
        self.call("schedule", name="a")
        def scan(*args):
            self.call("schedule", name="a", mode="off")
            return "empty", 0, False
        with patch.object(schedule, "scan", side_effect=scan):
            with self.assertRaisesRegex(ValueError, "changed during setup"):
                self.call("schedule", name="a", watch="run.log")
        self.assertEqual(self.data()["state"], "stopped")

    def test_timer_launch_failure_does_not_freeze_restart(self):
        self.call("schedule", name="a")
        _, _, db = duet.connect(self.root)
        self.addCleanup(db.close)
        with patch.dict(os.environ, AGENT_DUET_NO_SCHEDULER="0"), \
                patch.object(schedule, "launch", side_effect=[OSError("failure"), SimpleNamespace(pid=os.getpid())]):
            with self.assertRaises(OSError):
                schedule.start_timer(self.root, db)
            self.assertEqual(schedule.start_timer(self.root, db), os.getpid())
            self.assertNotIn("timer_error", schedule.load(db))

    def start(self):
        with patch.object(autopilot, "launch", return_value=SimpleNamespace(pid=os.getpid())):
            return self.call("autopilot_start", requester="a", goal="Do the work", acceptance="test")

    def test_schedule_blocks_background_owner_before_first_wake(self):
        self.call("schedule", name="a")
        with self.assertRaisesRegex(ValueError, "schedule"):
            self.start()

    def test_lost_launch_recoverable_after_grace_period(self):
        rid = self.start()["run_id"]
        _, _, db = autopilot.database(self.root)
        with db:
            db.execute("UPDATE autoruns SET pid=NULL,updated=? WHERE id=?", (time.time()-90, rid))
        db.close()
        self.assertEqual(self.call("autopilot_status", run_id=rid)["state"], "interrupted")

    def test_user_stop_wins_over_racing_review(self):
        rid = self.start()["run_id"]
        dispatch = duet.dispatch
        calls = []
        def fake(op, args):
            if op == "consult":
                calls.append(args["provider"])
                return {"job_id": str(len(calls))}
            if op == "job":
                if len(calls) == 2:
                    _, _, db = autopilot.database(self.root)
                    with db:
                        db.execute("UPDATE autoruns SET stop=1 WHERE id=?", (rid,))
                    db.close()
                data = dict(status="complete", evidence=["verified"], summary="reviewed")
                return dict(status="completed", id=args["job_id"], result={"answer":"DUET_RESULT: "+json.dumps(data)})
            if op == "cancel":
                return {}
            return dispatch(op, args)
        with patch.object(duet, "dispatch", side_effect=fake):
            autopilot.runner(self.root, rid)
        self.assertEqual(calls, ["codex", "claude"])
        self.assertEqual(self.call("autopilot_status", run_id=rid)["state"], "cancelled")

    def test_blank_evidence_is_not_verification(self):
        report = autopilot.parse_report('DUET_RESULT: {"status":"complete","summary":"x","evidence":["  "]}')
        self.assertFalse(report["evidence"])
