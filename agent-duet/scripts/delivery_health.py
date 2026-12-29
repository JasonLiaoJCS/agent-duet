"""Small, local, content-free delivery report for a project handoff."""
from collections import Counter
import json
from statistics import median


def summarize(db, now, sample=50):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='native_attempts'").fetchone():
        return {}
    active = db.execute("SELECT * FROM native_run").fetchone()
    if not active:
        return {}
    report = {}
    for provider in ("codex", "claude"):
        # Only inspect the active pair's traffic. No message content, command output
        # or exception text is included in the returned summary.
        rows = db.execute("""SELECT a.message_id,a.state,a.result,m.seen,m.created,m.ack
                             FROM native_attempts a JOIN messages m ON m.id=a.message_id
                             JOIN peers p ON p.name=m.recipient
                             WHERE a.run_id=? AND p.provider=? ORDER BY a.updated DESC LIMIT ?""",
                          (active["id"], provider, sample)).fetchall()
        if not rows:
            continue
        states = Counter()
        unread, delay = [], []
        resume_warnings = 0
        for row in rows:
            states[row["state"]] += 1
            if row["state"] == "queued":
                try:
                    result = json.loads(row["result"])
                except (ValueError, TypeError):
                    result = {}
                if isinstance(result, dict) and "could not resume" in str(result.get("stderr", "")).lower():
                    resume_warnings += 1
            if row["seen"] is not None:
                delay.append(max(0, row["seen"] - row["created"]))
            elif row["ack"] is None:
                unread.append(row)
        stats = {"sample_size": len(rows), "transports": dict(states),
                 "read_receipts": len(delay), "open_unread": len(unread),
                 "median_seconds_to_receipt": round(median(delay), 1) if delay else None}
        if resume_warnings:
            stats["queue_resume_warnings"] = resume_warnings
        if unread:
            oldest = min(unread, key=lambda row: row["created"])
            stats["oldest_unread_minutes"] = round(max(0, now - oldest["created"]) / 60, 1)
            stats["oldest_unread_message"] = oldest["message_id"]
        if active["state"] != "active":
            stats["next"] = "Pairing is %s. Leave it stopped." % active["state"]
        elif unread and stats["oldest_unread_minutes"] >= 5:
            stats["next"] = ("Check duet_native_status check=true and peer activity. Keep the existing message. "
                             "Do not repeat an accepted or uncertain wake.")
        report[provider] = stats
    return report
