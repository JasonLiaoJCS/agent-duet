"""Same-user rendezvous. No listener, transcript scanning, or persistent worker."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
import uuid

import native

TTL = 600


def _enroll(db, side, now):
    provider, sid = side["provider"], side["session"]
    row = db.execute("SELECT name FROM peers WHERE provider=? AND session=? ORDER BY seen DESC LIMIT 1",
                     (provider, sid)).fetchone()
    name = row["name"] if row else provider + "-" + sid
    if not row:
        if db.execute("SELECT 1 FROM peers WHERE name=?", (name,)).fetchone():
            raise ValueError("Participant name already belongs to another session")
        db.execute("INSERT INTO peers VALUES(?,?,?,?)", (name, provider, sid, now))
    else:
        db.execute("UPDATE peers SET seen=? WHERE name=?", (now, name))
    db.execute("INSERT OR IGNORE INTO native_bindings VALUES(?,?,?,?,?)", (name, sid, sid, "", now))
    if db.execute("SELECT session FROM native_bindings WHERE name=?", (name,)).fetchone()[0] != sid:
        raise ValueError("Existing binding belongs to a different conversation")
    return name


def _match(d, first, second, ticket):
    path = first["root"] or second["root"]
    if not path:
        # Two projectless chats can still exchange messages. Never infer a shared
        # working tree or grant either chat permission to work outside its scope.
        folder = d.user_dir() / "rooms" / ticket
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = str(folder)
    root, _, db = d.connect(path)
    with closing(db), db:
        native.schema(db)
        db.commit()  # schema migration may have updated old rows
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        project = db.execute("SELECT * FROM project").fetchone()
        if project and project["root"] != os.path.normcase(str(root)):
            raise ValueError("Project state belongs to another root")
        if not project:
            db.execute("INSERT INTO project VALUES(1,?,?,?,?)", (
                uuid.uuid4().hex, os.path.normcase(str(root)), root.name,
                first["goal"] or second["goal"] or "Pair conversations; await the user's task."))
            project = db.execute("SELECT * FROM project").fetchone()
        native.guard_supervisor(db)
        run = db.execute("SELECT * FROM native_run").fetchone()
        if run:
            if run["state"] != "active":
                raise ValueError("Pairing is stopped. Resume explicitly with duet_native_start first.")
            if {d.conversation(db, run[k]) for k in ("first_peer", "second_peer")} != {
                    (s["provider"], s["session"]) for s in (first, second)}:
                raise ValueError("Another pair is active here. Use its original conversations or a separate root.")
        names = [_enroll(db, side, now) for side in (first, second)]
        if not run:
            native.create_run(db, names, now)
        ids = []
        for sender, recipient in (names, names[::-1]):
            key = "pair-" + ticket
            db.execute("INSERT OR IGNORE INTO messages(sender,recipient,kind,body,dedupe,created) VALUES(?,?,?,?,?,?)",
                       (sender, recipient, "message", "Agent Duet matched both local requests. "
                        "Check the shared task and acknowledge this pairing notice. No new authorization.", key, now))
            ids.append(db.execute("SELECT id FROM messages WHERE sender=? AND dedupe=?", (sender, key)).fetchone()[0])
        return dict(root=str(root), project_id=project["id"], goal=project["goal"],
                    goal_check=any(s["goal"] and s["goal"] != project["goal"] for s in (first, second)),
                    names=names, messages=ids, mailbox_only=not (first["root"] or second["root"]))


def pair(d, args):
    provider = args["provider"]
    if provider not in ("codex", "claude"):
        raise ValueError("Choose codex or claude")
    session = d.stable_session(args.get("session") or os.getenv(
        "CODEX_THREAD_ID" if provider == "codex" else "CLAUDE_CODE_SESSION_ID"))
    if not session:
        raise ValueError("Pass your actual conversation UUID as session")
    code = args.get("code", f"{secrets.randbelow(1000000):06d}")
    if not isinstance(code, str) or not re.fullmatch("[0-9]{1,32}", code):
        raise ValueError("Use 1–32 digits as text, including any leading zeros")
    root = None
    if args.get("root"):
        path = Path(args["root"]).expanduser()
        if not path.is_absolute() or not path.is_dir():
            raise ValueError("Use an existing absolute project directory or omit root")
        root = str(path.resolve())
    goal = args.get("goal", "")
    if not isinstance(goal, str) or len(goal) > 10000:
        raise ValueError("Use a short text goal")
    wait = max(0, min(45, int(args.get("wait_seconds", 0))))
    side = dict(provider=provider, session=session, root=root, goal=goal)
    home = d.user_dir()
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = hashlib.sha256(code.encode()).hexdigest()
    with closing(sqlite3.connect(home / "pairs.sqlite3", timeout=15)) as reg:
        reg.execute("CREATE TABLE IF NOT EXISTS tickets (key TEXT PRIMARY KEY, expires REAL, data TEXT)")
        with reg:
            reg.execute("BEGIN IMMEDIATE")
            now = time.time()
            reg.execute("DELETE FROM tickets WHERE expires<=?", (now,))
            row = reg.execute("SELECT expires,data FROM tickets WHERE key=?", (key,)).fetchone()
            if not row:
                data = dict(ticket=uuid.uuid4().hex, sides=[side])
                expires = now + TTL
            else:
                expires, raw = row
                data = json.loads(raw)
            sides = data["sides"]
            first = sides[0]
            index = int(first["provider"] != provider)
            if any(s["root"] and root and Path(s["root"]) != Path(root) for s in sides):
                raise ValueError("This code is pending for a different project. Check the root or use a new code.")
            new_match = index == len(sides)
            if new_match:
                if first["session"] == session:
                    raise ValueError("Two distinct conversations are required")
                data["match"] = _match(d, first, side, data["ticket"])
                sides.append(side)
            elif sides[index]["session"] != session:
                raise ValueError("Code already claimed by a different session. Choose another code.")
            elif not index and "match" not in data:
                if root:
                    first["root"] = root
                if goal:
                    first["goal"] = goal
                data["waiting_until"] = now + wait
            reg.execute("INSERT OR REPLACE INTO tickets VALUES(?,?,?)", (key, expires, json.dumps(data)))
        deadline = time.monotonic() + wait
        while "match" not in data and time.monotonic() < deadline:
            time.sleep(min(.3, max(0, deadline - time.monotonic())))
            row = reg.execute("SELECT data FROM tickets WHERE key=?", (key,)).fetchone()
            if not row or (current := json.loads(row[0]))["ticket"] != data["ticket"]:
                return {"status": "expired"}
            data = current
    if "match" not in data:
        return dict(status="waiting", code=code, expires_at=expires,
                    next="在另一邊說「開配 " + code + "」。同一台電腦、同一使用者，十分鐘內有效。")
    match = data["match"].copy()
    names, ids = match.pop("names"), match.pop("messages")
    result = dict(match, status="paired", name=names[index], peer=names[1-index],
                  incoming_id=ids[1-index], outgoing_id=ids[index], verified=False,
                  next="Read duet_inbox, acknowledge the pairing notice and agree on scope before work.")
    if new_match:
        d.keep_out_of_git(Path(match["root"]))
        if data.get("waiting_until", 0) <= time.time() and not match["mailbox_only"]:
            try:
                result["wake"] = d.dispatch("native_wake", dict(root=match["root"], project_id=match["project_id"],
                                                               name=names[1], message_id=ids[1]))
            except Exception as exc:
                result["wake"] = {"status": "unknown", "error": str(exc)}
    return result
