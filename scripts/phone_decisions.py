#!/usr/bin/env python3
"""Decisions on the phone through Apple Reminders (iCloud): tick = yes, delete = no, leave it = it waits.

  phone_decisions.py sync [--dry-run]        apply the answers on list "Decisions", then offer what waits
  phone_decisions.py alert <title> <body>    one reminder in list "Jarvis" that alerts on the phone in a minute
  phone_decisions.py selftest                the sync rules against a fake Reminders; no Apple calls

What goes on the list:
  role     a role-scout role still open            tick = applied   delete = skipped
  upgrade  a scout proposal paused on its plan     tick = Go: the builder works on its own branch, never merged
                                                   delete = Defer a week
  idea     an idea-engine idea, at most 5 at once  tick = research it: the console's Dive deeper, pre-approved
           (new, last 14 days, newest first,              (no plan stop; standard depth, $5 cap, 2 tasks at once)
           mixed across the four types)            delete = acknowledged (dismissed)
A built upgrade's review (Apply or Discard onto your checkout) stays in VS Code, and so does mail: its text can
carry employer content, which leaves the Mac only as a count. Idea titles go out since 2026-12-14 regardless of
clients (principal's call); roles and upgrades still pass the outbound gate.

Safety: an answer acts only through the id map this script saved when it made the reminder; reminder text is
never parsed. A reminder counts as deleted only after two successful reads in a row miss it. A missing list
changes nothing: the map is dropped and the items are offered again. Name and body pass scripts/outbound_gate.py
in public mode; a flagged item stays off the phone. Every answer goes to decisions.jsonl.
A Go that waits for a free builder slot stays on the list, ticked, and later syncs launch it.
Don't use "Clear completed" on this list: a cleared tick reads as a deletion, so yes becomes no (the safe way).
--dry-run writes nothing of its own, but role_scout's own sync may still mark old roles stale.
"""
import collections
import datetime as dt
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "output" / "phone-decisions"
STATE, LEDGER, LOG = OUT / "state.json", OUT / "decisions.jsonl", REPO / "output" / "phone-decisions.log"
TASKS = REPO / "output" / "tasks"
TASKS_PY = REPO / "webapp" / "tasks.py"
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "resources/skills/workflow-ops/role-scout/scripts"))
sys.path.insert(0, str(REPO / "resources/skills/workflow-ops/idea-engine/scripts"))
import ideas  # noqa: E402
import outbound_gate  # noqa: E402
import role_scout  # noqa: E402

LIST, ALERT_LIST = "Decisions", "Jarvis"
MAX_ON_LIST = 8   # open items on the phone at once: the list must stay readable at breakfast
MAX_PER_KIND = {"idea": 5}   # ideas take at most 5 of the MAX_ON_LIST slots
# Principal, 2026-12-14: "5 ideas reach my phone. titles only regardless of clients". So idea titles skip the
# outbound gate (a review had found client, prospect or price wording in >= 48 of 143); only the title goes out.
IDEAS_TO_PHONE = True
IDEA_DAYS = 14   # older ideas expire (ideas.py expire), so they are not offered
IDEA_LABEL = {"linkedin": "post", "learning": "learn", "research": "research", "challenge": "challenge"}
CLI_ENV = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}

# AppleScript gets every value as an argument, never spliced into the script text.
AS_READ = """on run argv
tell application "Reminders"
  if not (exists list (item 1 of argv)) then return "NOLIST"
  set out to ""
  repeat with r in (reminders of list (item 1 of argv))
    set out to out & (id of r) & tab & (completed of r) & linefeed
  end repeat
  return out
end tell
end run"""
AS_ADD = """on run argv
tell application "Reminders"
  if not (exists list (item 1 of argv)) then make new list with properties {name:(item 1 of argv)}
  set r to make new reminder at end of list (item 1 of argv) with properties {name:(item 2 of argv), body:(item 3 of argv)}
  if (item 4 of argv) is not "" then set remind me date of r to (current date) + ((item 4 of argv) as integer)
  return id of r
end tell
end run"""
AS_DELETE = """on run argv
tell application "Reminders"
  if exists list (item 1 of argv) then delete (every reminder of list (item 1 of argv) whose id is (item 2 of argv))
end tell
end run"""


def osa(script, *args, timeout=180):   # Reminders under launchd once took > 60 s at night (2026-12-13)
    r = subprocess.run(["osascript", "-e", script, *args], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError(f"osascript: {r.stderr.strip()[-300:]}")
    return r.stdout.strip()


def read_list():
    """{reminder id: completed} for the list, or None when the list does not exist."""
    out = osa(AS_READ, LIST)
    if out == "NOLIST":
        return None
    return {rid: done == "true" for rid, done in (line.split("\t") for line in out.splitlines() if "\t" in line)}


APPLE = {"read": read_list, "add": lambda name, body: osa(AS_ADD, LIST, name, body, ""),
         "delete": lambda rid: osa(AS_DELETE, LIST, rid)}


def load(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    tmp.replace(path)


def open_items():
    """What waits for a yes or no: {key: {kind, ref, name, body}}."""
    items = {}
    for r in role_scout.sync()["roles"].values():
        if r["status"] == "new":
            items[f"role:{r['id']}"] = {
                "kind": "role", "ref": r["id"], "name": f"Role: {r['title']} at {r['company']} (fit {r['fit']})",
                "body": f"{r['url']}\nTick: you applied. Delete: skip it."}
    return items | upgrade_items(TASKS) | (idea_items(ideas.ideas()) if IDEAS_TO_PHONE else {})


def idea_items(all_ideas, now=None):
    """Open ideas of the last IDEA_DAYS, newest of each type first, then the next newest of each, and so on."""
    cutoff = ((now or dt.datetime.now()) - dt.timedelta(days=IDEA_DAYS)).strftime("%Y-%m-%dT%H:%M")
    fresh = sorted((i for i in all_ideas if i["status"] == "new" and i["created"] >= cutoff), key=lambda i: i["created"], reverse=True)
    rank = {}
    for i in fresh:
        rank[i["id"]] = (sum(1 for j in fresh if j["type"] == i["type"] and j["created"] > i["created"]), fresh.index(i))
    items = {}
    for i in sorted(fresh, key=lambda i: rank[i["id"]]):
        items[f"idea:{i['id']}"] = {
            "kind": "idea", "ref": i["id"], "name": f"Idea ({IDEA_LABEL.get(i['type'], 'idea')}): {i['title']}",
            "body": "Tick: research it (report in output/research, at most $5). Delete: dismiss it."}
    return items


def upgrade_items(tasks):
    items = {}
    for st in sorted(tasks.glob("*-upgrade-*/STATUS.json")) if tasks.is_dir() else []:
        s = load(st, {})
        task = (st.parent / "TASK.md").read_text(errors="ignore") if (st.parent / "TASK.md").is_file() else ""
        # the folder name alone also matches a console plan about some client's upgrade; only scout proposals qualify
        if s.get("state") != "needs_input" or s.get("stage") != "plan" or not re.search(r"^runner: upgrade$", task, re.M):
            continue
        title = re.search(r"^title: (.*)$", task, re.M)
        items[f"upgrade:{st.parent.name}"] = {
            "kind": "upgrade", "ref": st.parent.name, "name": f"Upgrade: {title.group(1) if title else st.parent.name}",
            "body": f"{s.get('question', '')}\nTick: build it on its own branch (never merged; you apply it in VS Code). "
                    "Delete: defer a week."}
    return items


def flagged(item):
    if item["kind"] == "idea":   # the principal's call above; the body is fixed text
        return False
    return bool(outbound_gate.scan(f"{item['name']}\n{item['body']}", public=True))


def answer(kind, ref, yes, pending=False):
    """Your call, written through the job's own state writer. Returns "ok", or "pending" while a Go waits for
    a free builder slot (tasks.py runs at most 2 tasks); a pending call is retried with a plain tick."""
    if kind == "role":
        role_scout.mark(ref, "applied" if yes else "skipped")
        return "ok"
    if kind == "idea" and not yes:
        ideas.set_status(ref, "acknowledged")
        return "ok"
    if kind == "idea":   # a pending dive was written but waits for a free slot: tick its task
        done = next((i for i in ideas.ideas() if i["id"] == ref), {}).get("tasks", [])
        cmd = ["tick", done[-1]] if pending and done else ["dive", ref]
    elif kind == "upgrade":
        cmd = ["tick", ref] if pending else ["answer", ref, "Go" if yes else "Defer a week"]
    else:
        raise ValueError(f"unknown kind {kind}")
    r = subprocess.run(["uv", "run", "-q", "--with", "fastapi", str(TASKS_PY), *cmd],
                       cwd=REPO, env=CLI_ENV, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:])
    state = re.search(r": (\w+)", r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")
    state = state.group(1) if state else "?"
    if state in ("resuming", "queued"):
        return "pending"
    if state not in ("working", "done"):   # launched, or the deferral recorded
        raise RuntimeError(f"tasks.py left {ref} in state {state}")
    return "ok"


def settle(io, rid, o, yes, act, offered, state, state_path, ledger_path, log, live=True, pending=False):
    """Act on one answer, write the ledger, take the reminder off the list (a pending Go keeps it)."""
    try:
        # a role can always be marked (a ticked role may have gone stale since); an upgrade only while it waits
        result = act(o["kind"], o["ref"], yes, pending) if live or pending or o["kind"] == "role" else "skipped: no longer waiting"
    except (SystemExit, Exception) as e:   # role_scout.mark exits on an unknown id; one item must not stop the rest
        result = f"error: {e}"
        log.append(f"{o['key']}: {result}")
    if result == "pending":
        o["pending"] = True
        log.append(f"{o['key']}: Go waits for a free builder slot")
    else:
        with ledger_path.open("a") as f:
            f.write(json.dumps({"ts": dt.datetime.now().isoformat(timespec="seconds"), "key": o["key"],
                                "answer": "yes" if yes else "no", "result": result}) + "\n")
        if yes:
            io["delete"](rid)
        del offered[rid]
    save(state_path, state)


def sync(io, items, act, is_flagged, state_path=STATE, ledger_path=LEDGER, dry=False):
    """Apply the answers, then fill the list. Returns the log lines."""
    state = load(state_path, {"offered": {}})
    offered, log = state["offered"], []
    seen = io["read"]()
    if seen is None:
        if offered:
            log.append(f"list '{LIST}' is gone: {len(offered)} offered item(s) dropped unanswered, offered again")
        offered.clear()
        seen = {}
    waiting = items()
    for rid, o in list(offered.items()):
        if o.get("pending"):   # a Go that waited for a slot: launch it now, reminder stays until it ran
            if rid in seen:
                o["miss"] = 0
            log.append(f"{o['key']}: pending Go, retried")
            if not dry:
                settle(io, rid, o, True, act, offered, state, state_path, ledger_path, log, pending=True)
            continue
        if rid in seen and not seen[rid]:
            o["miss"] = 0
            if o["key"] not in waiting:   # settled elsewhere (VS Code, gone stale): take it off the phone
                log.append(f"{o['key']}: no longer waiting, reminder removed")
                if not dry:
                    io["delete"](rid)
                    del offered[rid]
            continue
        if rid not in seen:
            o["miss"] = o.get("miss", 0) + 1
            if o["miss"] < 2:
                log.append(f"{o['key']}: missing once, waiting for a second read")
                continue
        yes = rid in seen
        log.append(f"{o['key']}: {'yes' if yes else 'no'}")
        if not dry:
            settle(io, rid, o, yes, act, offered, state, state_path, ledger_path, log, live=o["key"] in waiting)
    on_list = {o["key"] for o in offered.values()}
    per_kind = collections.Counter(o.get("kind") for o in offered.values())
    for key, it in waiting.items():
        if len(on_list) >= MAX_ON_LIST:
            break
        if key in on_list or per_kind[it["kind"]] >= MAX_PER_KIND.get(it["kind"], MAX_ON_LIST):
            continue
        if is_flagged(it):
            log.append(f"{key}: held back by the outbound gate")
            continue
        log.append(f"{key}: offered")
        on_list.add(key)   # counted in a dry run too, so it reports what a live sync would offer
        per_kind[it["kind"]] += 1
        if dry:
            continue
        rid = io["add"](it["name"][:180], it["body"])
        offered[rid] = {"key": key, "kind": it["kind"], "ref": it["ref"], "at": dt.datetime.now().isoformat(timespec="seconds"), "miss": 0}
        save(state_path, state)   # the id map is on disk before the next reminder is made
    if not dry:
        save(state_path, state)
    return log


def alert(title, body):
    """Fails loudly into the log: run_agent.sh calls it with output discarded."""
    try:
        osa(AS_ADD, ALERT_LIST, title, body, "60", timeout=20)
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        with LOG.open("a") as f:
            f.write(f"[{dt.datetime.now():%F %T}] alert '{title}' failed: {e}\n")
        raise


class FakeReminders:
    """Reminders for the selftest: reminder id → completed, or None for a deleted list."""
    def __init__(self):
        self.items, self.n = {}, 0

    def read(self):
        return None if self.items is None else dict(self.items)

    def add(self, name, body):   # like AS_ADD, makes the list when it is missing
        self.n += 1
        self.items = {} if self.items is None else self.items
        self.items[f"r{self.n}"] = False
        return f"r{self.n}"

    def delete(self, rid):
        self.items.pop(rid, None)


def selftest():
    fake, calls = FakeReminders(), []
    io = {"read": fake.read, "add": fake.add, "delete": fake.delete}
    item = lambda kind, ref, name: {"kind": kind, "ref": ref, "name": name, "body": ""}
    items = {"role:a": item("role", "a", "Role: A"), "upgrade:u": item("upgrade", "u", "Upgrade: U"),
             "role:x": item("role", "x", "Role: secret client")}

    slots = {"free": True}

    def act(kind, ref, yes, pending=False):
        calls.append((kind, ref, yes) + (("retry",) if pending else ()))
        if ref == "bad":
            sys.exit("unknown role bad")
        return "ok" if slots["free"] else "pending"

    with tempfile.TemporaryDirectory() as tmp:
        st, led = Path(tmp) / "state.json", Path(tmp) / "decisions.jsonl"
        run = lambda: sync(io, lambda: dict(items), act, lambda it: "secret" in it["name"], st, led)
        rid = lambda key: next(r for r, o in load(st, {})["offered"].items() if o["key"] == key)

        run()
        assert sorted(o["key"] for o in load(st, {})["offered"].values()) == ["role:a", "upgrade:u"], "offered; gate holds role:x"
        ra, ru = rid("role:a"), rid("upgrade:u")
        fake.items[ra] = True   # ticked
        fake.delete(ru)         # deleted on the phone
        run()
        assert calls == [("role", "a", True)], f"a tick acts at once, a deletion waits for a second read: {calls}"
        assert ra not in fake.items, "a ticked reminder is removed"
        items.pop("role:a")
        run()
        assert calls[-1] == ("upgrade", "u", False), "second miss = no"
        assert len(led.read_text().splitlines()) == 2, "every answer lands in the ledger"

        items["upgrade:v"] = item("upgrade", "v", "Upgrade: V")
        run()
        kept, fake.items, n = fake.items, None, len(calls)   # the whole list deleted
        old = set(load(st, {})["offered"])
        run()
        assert len(calls) == n and not old & set(load(st, {})["offered"]), "a missing list answers nothing; items offered anew"

        fake.items = kept
        items["role:bad"] = item("role", "bad", "Role: Bad")
        save(st, {"offered": {"rb": {"key": "role:bad", "kind": "role", "ref": "bad", "miss": 0},
                              "rv": {"key": "upgrade:v", "kind": "upgrade", "ref": "v", "miss": 0}}})
        fake.items = {"rb": True, "rv": True}
        log = run()
        assert any("role:bad: error" in x for x in log) and calls[-1] == ("upgrade", "v", True), "an error stops one item, not the run"

        items.pop("upgrade:v")
        save(st, {"offered": {"rz": {"key": "upgrade:v", "kind": "upgrade", "ref": "v", "miss": 0}}})
        fake.items, n = {"rz": False}, len(calls)
        run()
        assert len(calls) == n and "rz" not in fake.items, "settled elsewhere: reminder removed, nothing answered"

        items["upgrade:w"] = item("upgrade", "w", "Upgrade: W")
        save(st, {"offered": {"rw": {"key": "upgrade:w", "kind": "upgrade", "ref": "w", "miss": 0}}})
        fake.items, slots["free"] = {"rw": True}, False
        run()
        assert "rw" in fake.items and load(st, {})["offered"]["rw"].get("pending"), "a Go without a free slot stays, pending"
        slots["free"] = True
        run()
        assert "rw" not in fake.items and "rw" not in load(st, {})["offered"], "the pending Go launched on a later sync"
        assert calls[-1] == ("upgrade", "w", True, "retry"), "a pending Go is retried as a tick, not answered twice"

        save(st, {"offered": {"rs": {"key": "role:gone-stale", "kind": "role", "ref": "s", "miss": 0}}})
        fake.items = {"rs": True}
        run()
        assert calls[-1] == ("role", "s", True), "a ticked role is marked applied even after it went stale"

        before, n = load(st, {}), len(calls)
        items["upgrade:y"] = item("upgrade", "y", "Upgrade: Y")
        fake.items = {r: True for r in before["offered"]}
        sync(io, lambda: dict(items), act, lambda it: False, st, led, dry=True)
        dry_log = sync({"read": lambda: {}, "add": None, "delete": None},
                       lambda: {f"idea:d{n}": item("idea", f"d{n}", "Idea") for n in range(9)},
                       act, lambda it: False, Path(tmp) / "empty.json", led, dry=True)
        assert sum("offered" in x for x in dry_log) == 5, f"a dry run reports the live cap: {dry_log}"
        assert len(calls) == n and load(st, {}) == before and len(fake.items) == len(before["offered"]), "a dry run changes nothing"

        tasks = Path(tmp) / "tasks"
        for name, runner in (("20261213-0830-upgrade-1-x", "upgrade"), ("20261213-0900-plan-the-erp-upgrade-for-y", "plan")):
            (tasks / name).mkdir(parents=True)
            (tasks / name / "TASK.md").write_text(f"---\ntitle: T\nrunner: {runner}\n---\n")
            save(tasks / name / "STATUS.json", {"state": "needs_input", "stage": "plan", "question": "Go?"})
        assert list(upgrade_items(tasks)) == ["upgrade:20261213-0830-upgrade-1-x"], "only scout proposals reach the phone"

        now = dt.datetime(2026, 12, 13, 21, 45)
        idea = lambda iid, typ, created, status="new": {"id": iid, "type": typ, "created": created, "status": status,
                                                        "title": iid, "value": "v"}
        pool = [idea("c1", "challenge", "2026-12-13T18:35"), idea("c2", "challenge", "2026-12-12T18:35"),
                idea("l1", "linkedin", "2026-12-11T18:35"), idea("r1", "research", "2026-12-10T18:35"),
                idea("old", "learning", "2026-11-20T18:35"), idea("ack", "learning", "2026-12-13T18:35", "acknowledged"),
                idea("c3", "challenge", "2026-12-09T18:35")]
        ranked = list(idea_items(pool, now))
        assert ranked == ["idea:c1", "idea:l1", "idea:r1", "idea:c2", "idea:c3"], f"newest per type first: {ranked}"
        assert "Tick: research it" in idea_items(pool, now)["idea:c1"]["body"]
        assert all("v" not in it["body"].split("Tick")[0] for it in idea_items(pool, now).values()), "only the title goes out"
        real_scan, outbound_gate.scan = outbound_gate.scan, lambda *a, **k: ["names an account"]
        try:   # a gate that flags everything still lets an idea title through
            assert IDEAS_TO_PHONE is True and not flagged({"kind": "idea", "name": "Idea: <client>", "body": "b"}), \
                "idea titles go out regardless of clients (principal, 2026-12-14)"
        finally:
            outbound_gate.scan = real_scan

        st2, fake2 = Path(tmp) / "state2.json", FakeReminders()
        io2 = {"read": fake2.read, "add": fake2.add, "delete": fake2.delete}
        many = {f"idea:i{n}": item("idea", f"i{n}", f"Idea: {n}") for n in range(7)} | {"role:z": item("role", "z", "Role: Z")}
        sync(io2, lambda: dict(many), act, lambda it: False, st2, led)
        kinds = collections.Counter(o["kind"] for o in load(st2, {})["offered"].values())
        assert kinds == {"idea": 5, "role": 1}, f"at most 5 ideas at once, roles still offered: {kinds}"
        fresh = dict(many) | {"idea:new": item("idea", "new", "Idea: newest")}
        sync(io2, lambda: dict(fresh), act, lambda it: False, st2, led)
        assert "idea:new" not in {o["key"] for o in load(st2, {})["offered"].values()}, "a newer idea waits for a free idea slot"

    real_get, real_packs, real_scan = outbound_gate.employer.get, outbound_gate.employer.packs, outbound_gate.scan
    try:
        outbound_gate.employer.packs = lambda: ["x"]
        outbound_gate.employer.get = lambda key, default=None, slug=None: (
            ["Acme Widgets", "AWX"] if key == "confidentiality.client_names" else real_get(key, default, slug))
        assert outbound_gate.scan("the AWX sample", public=True), "a pack client name blocks public text"
        assert not [f for f in outbound_gate.scan("the AWX sample", recipients=["a@awx.example"]) if "AWX" in f], \
            "mail keeps its own rules: a pack name alone never blocks a reply to that client"
        modes = []
        outbound_gate.scan = lambda text, public=False, **kw: modes.append(public) or []
        assert not flagged({"kind": "role", "name": "n", "body": "b"}) and modes == [True], "the phone is checked as public text"
    finally:
        outbound_gate.employer.get, outbound_gate.employer.packs, outbound_gate.scan = real_get, real_packs, real_scan

    seen, real = [], (subprocess.run, ideas.set_status, ideas.ideas)
    try:
        ideas.set_status = lambda iid, status: seen.append(("status", iid, status))
        ideas.ideas = lambda: [{"id": "i1", "tasks": ["20261213-2200-deeper-x"]}]
        out = {"text": "20261213-2200-deeper-x: working"}
        subprocess.run = lambda cmd, **kw: (seen.append(("run", cmd[-2:])), subprocess.CompletedProcess(cmd, 0, out["text"], ""))[1]
        assert answer("idea", "i1", False) == "ok" and seen[-1] == ("status", "i1", "acknowledged"), "delete = dismissed"
        assert answer("idea", "i1", True) == "ok" and seen[-1] == ("run", ["dive", "i1"]), "tick = dive"
        out["text"] = "20261213-2200-deeper-x: queued"
        assert answer("idea", "i1", True) == "pending", "no free slot: pending, retried later"
        assert answer("idea", "i1", True, pending=True) == "pending" and seen[-1] == ("run", ["tick", "20261213-2200-deeper-x"]), \
            "a pending dive ticks its own task and never starts a second one"
    finally:
        subprocess.run, ideas.set_status, ideas.ideas = real
    print("selftest: ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["sync"]:
        dry = "--dry-run" in a
        OUT.mkdir(parents=True, exist_ok=True)
        lock = (OUT / ".lock").open("w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:   # not a failure: the running sync does the work (health_check reads the exit)
            print(f"[{dt.datetime.now():%F %T}] another sync is running; skipped")
            sys.exit(0)
        lines = sync(APPLE, open_items, answer, flagged, dry=dry)
        print(f"[{dt.datetime.now():%F %T}] sync{' (dry run)' if dry else ''}: " + ("; ".join(lines) or "nothing to do"))
    elif a[:1] == ["alert"] and len(a) == 3:
        alert(a[1], a[2])
    elif a[:1] == ["selftest"]:
        selftest()
    else:
        sys.exit(__doc__)
