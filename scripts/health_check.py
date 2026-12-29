#!/usr/bin/env python3
"""Nightly health check: did tonight's jobs run, and did their results arrive? One reminder on the phone if not.

  health_check.py run [--dry-run]   launchd com.cbrain.health-check, daily 22:30 (or at wake, if the Mac slept)
  health_check.py selftest          the checks on fake inputs; no Apple calls

Why: a job's exit status says the launcher ran, not that the result arrived (2026-12-13: the wrap-up crashed, the
07:00 reminder was missing, and nothing told anyone). So it checks both:
  jobs       com.cbrain.* launchd jobs whose last exit was an error and whose log was written in the last 26 h, so
             a weekly job's old failure is not reported every night (a SIGTERM restart is no error); and every
             ledgered agent run (output/.runs/_ledger) that failed in the last 24 h
  results    on a night the wrap-up offered podcasts: it finished (collected_at), and the "Podcasts ready" /
             "Briefing ready" reminder exists; a missing one is made again (wrapup.py morning) and reported.
             It waits up to 30 min for a running wrapup.py collect, then checks, or reports that it still runs. Sun-Thu after 19:00: the day's briefing exists. The play
             watcher still has Full Disk Access.
  issues     run-forensics issues back after a fix, reported when that set changes, not every night
"The night" is the day before when the run starts before noon (the Mac slept through 22:30).
Problems go to one reminder "Health: <n> problem(s)" in list "Jarvis", alerting at the next 07:00; a clean night
deletes it. Only job names and fixed wording leave the Mac. slack-intel is skipped (subscription, principal
2026-11-08). Every run is logged to output/health/<date>.json.
"""
import datetime as dt
import json
import plistlib
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "output" / "health"
LEDGER = REPO / "output" / ".runs" / "_ledger"
BRIEFINGS = REPO / "output" / "briefings"
WRAPUP = REPO / "resources/skills/workflow-ops/daily-intel-briefing/scripts/wrapup.py"
FORENSICS = REPO / "resources/skills/workflow-ops/run-forensics/scripts/forensics.py"
PLAY_LOG = REPO / "output" / "phone-play.log"
AGENTS = Path.home() / "Library" / "LaunchAgents"
LIST, PREFIX, MORNING = "Jarvis", "Health:", (7, 0)
SKIP = {"com.cbrain.slack-intel", "com.cbrain.slack-fetch", "slack-intel", "slack-fetch"}
SIGTERM = -15   # launchctl shows a restart by kickstart -k or a stop as -15: not a failure
RECENT_H = 26
COLLECT_WAIT_S, POLL_S = 1800, 30   # a slow wrap-up (podcast wait + Reminders retries) can run past 22:30
REPAIR_S = 1500   # wrapup.py morning: two attempts of three Reminders calls, each up to 180 s, plus counts()

AS_OPEN = """on run argv
tell application "Reminders"
  if not (exists list (item 1 of argv)) then return ""
  set AppleScript's text item delimiters to linefeed
  return (name of every reminder of list (item 1 of argv) whose completed is false) as text
end tell
end run"""
AS_RESET = """on run argv
tell application "Reminders"
  if exists list (item 1 of argv) then delete (every reminder of list (item 1 of argv) whose name starts with (item 2 of argv))
end tell
end run"""
AS_ADD = """on run argv
tell application "Reminders"
  if not (exists list (item 1 of argv)) then make new list with properties {name:(item 1 of argv)}
  set r to make new reminder at end of list (item 1 of argv) with properties {name:(item 2 of argv), body:(item 3 of argv)}
  set remind me date of r to (current date) + ((item 4 of argv) as integer)
end tell
end run"""


def osa(script, *args, timeout=180):
    """Reminders under launchd can stall at night (2026-12-13), so every call gets a second try."""
    for attempt in (1, 2):
        try:
            r = subprocess.run(["osascript", "-e", script, *args], capture_output=True, text=True, timeout=timeout)
            if r.returncode == 0:
                return r.stdout.strip()
            err = RuntimeError(f"osascript: {r.stderr.strip()[-200:]}")
        except subprocess.TimeoutExpired as e:
            err = e
        if attempt == 2:
            raise err


def night(now):
    """The day whose evening is checked: yesterday when the run starts before noon."""
    return (now.date() - dt.timedelta(days=1)) if now.hour < 12 else now.date()


def log_recent(label, now, agents=AGENTS):
    """True when the job's launchd log was written in the last RECENT_H hours, or its log is unknown."""
    try:
        with (agents / f"{label}.plist").open("rb") as f:
            p = plistlib.load(f)
        log = Path(p.get("StandardErrorPath") or p.get("StandardOutPath"))
        return dt.datetime.fromtimestamp(log.stat().st_mtime) >= now - dt.timedelta(hours=RECENT_H)
    except (OSError, ValueError, TypeError, plistlib.InvalidFileException):
        return True


def launchd_failures(listing, recent):
    """Jobs from `launchctl list` output whose last exit was an error and that ran recently."""
    out = []
    for line in listing.splitlines():
        parts = line.split("\t")
        if len(parts) != 3 or not parts[2].startswith("com.cbrain.") or parts[2] in SKIP:
            continue
        try:
            code = int(parts[1])
        except ValueError:
            continue
        if code not in (0, SIGTERM) and recent(parts[2]):
            out.append(f"{parts[2].removeprefix('com.cbrain.')} (exit {code})")
    return out


def ledger_failures(ledger, now):
    """Agent jobs with a failed run in the last 24 h: {job: count}."""
    since, out = now - dt.timedelta(hours=24), {}
    for f in ledger.glob("*.jsonl") if ledger.is_dir() else []:
        if f.stem in SKIP:
            continue
        for line in f.read_text(errors="ignore").splitlines()[-200:]:
            try:
                e = json.loads(line)
                ts = dt.datetime.fromisoformat(e["ts"].replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
            except (ValueError, KeyError, TypeError):
                continue
            if ts >= since and (e.get("exit_code") not in (0, None) or e.get("is_error") is True):
                out[f.stem] = out.get(f.stem, 0) + 1
    return out


def delivery(briefings, day, now, open_reminders, collecting):
    """(problems, repair date or None) for one night's podcast delivery and briefing."""
    problems, repair = [], None
    w_file = briefings / day.isoformat() / "wrapup.json"
    if w_file.is_file() and not collecting:
        try:
            w = json.loads(w_file.read_text())
        except (OSError, ValueError):
            w = {}
            problems.append("wrap-up state unreadable")
        if "collected_at" not in w:
            problems.append("wrap-up did not finish (podcasts may be missing)")
        if open_reminders is not None and not any(n.startswith(("Podcasts ready", "Briefing ready")) for n in open_reminders):
            repair = day.isoformat()
    evening_over = day < now.date() or now.hour >= 19
    if day.weekday() in (6, 0, 1, 2, 3) and evening_over and not (briefings / f"{day.isoformat()}.json").is_file():
        problems.append("no daily briefing that day")
    return problems, repair


def collecting():
    try:
        return subprocess.run(["pgrep", "-f", "wrapup.py collect"], capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def watcher_problem(log):
    """The play watcher lost Full Disk Access when its newest state line is "off"."""
    try:
        lines = [x for x in log.read_text(errors="ignore").splitlines() if x.startswith(("off:", "watching"))]
    except OSError:
        return None
    return "play watcher has no Full Disk Access" if lines and lines[-1].startswith("off:") else None


def forensics_regressed():
    try:
        r = subprocess.run(["/usr/bin/python3", str(FORENSICS), "status"], capture_output=True, text=True, timeout=120)
        return sorted(json.loads(r.stdout or "{}").get("regressed") or [])
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def previous(out, day):
    """The last health record before this night, or {}."""
    older = sorted(f for f in out.glob("????-??-??.json") if f.stem < day.isoformat()) if out.is_dir() else []
    try:
        return json.loads(older[-1].read_text()) if older else {}
    except (OSError, ValueError):
        return {}


def secs_to_morning(now):
    at = dt.datetime.combine(now.date(), dt.time(*MORNING))
    if now >= at:
        at += dt.timedelta(days=1)
    return max(60, int((at - now).total_seconds()))


def check(now, listing, ledger, briefings, open_reminders, play_log, regressed, before, recent, busy=False):
    """(problems, repair date or None, record fields to keep)."""
    day = night(now)
    problems = [f"job failed: {j}" for j in launchd_failures(listing, recent)]
    problems += [f"agent runs failed in 24 h: {j} ({n})" for j, n in sorted(ledger_failures(ledger, now).items())]
    d, repair = delivery(briefings, day, now, open_reminders, busy)
    problems += d
    if open_reminders is None:
        problems.append("Reminders did not answer, delivery not checked")
    if p := watcher_problem(play_log):
        problems.append(p)
    if regressed is None:
        problems.append("run-forensics status unreadable")
    elif regressed and regressed != before.get("forensics"):
        problems.append(f"run-forensics: {len(regressed)} issue(s) back after a fix ({', '.join(regressed)})")
    return problems, repair, {"night": day.isoformat(), "forensics": regressed if regressed is not None else before.get("forensics")}


def wait_for_collect(busy=collecting, sleep=None, limit=COLLECT_WAIT_S):
    """True while wrapup.py collect still runs after `limit` seconds; otherwise it finished and can be checked."""
    import time
    sleep = sleep or time.sleep
    for _ in range(limit // POLL_S):
        if not busy():
            return False
        sleep(POLL_S)
    return busy()


def run(dry=False, now=None):
    still_collecting = wait_for_collect()
    now = now or dt.datetime.now()
    listing = subprocess.run(["launchctl", "list"], capture_output=True, text=True, timeout=30).stdout
    try:
        open_reminders = osa(AS_OPEN, LIST).splitlines()
    except (RuntimeError, subprocess.TimeoutExpired):
        open_reminders = None
    before = previous(OUT, night(now))
    problems, repair, keep = check(now, listing, LEDGER, BRIEFINGS, open_reminders, PLAY_LOG, forensics_regressed(),
                                   before, lambda label: log_recent(label, now), still_collecting)
    if still_collecting:
        problems.append(f"wrap-up still running after {COLLECT_WAIT_S // 60} min: delivery not checked")
    if repair and not dry:
        try:
            r = subprocess.run(["/usr/bin/python3", str(WRAPUP), "morning", repair], capture_output=True, text=True, timeout=REPAIR_S)
            ok = r.returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        problems.append("07:00 podcast reminder was missing: made again" if ok
                        else "07:00 podcast reminder is missing and could not be made again")
    elif repair:
        problems.append("07:00 podcast reminder is missing (dry run: not repaired)")
    record = {"at": now.isoformat(timespec="seconds"), "problems": problems} | keep
    print(json.dumps(record, indent=1), flush=True)
    if dry:
        return problems
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{keep['night']}.json").write_text(json.dumps(record, indent=1))
    try:
        osa(AS_RESET, LIST, PREFIX)
        if problems:
            osa(AS_ADD, LIST, f"{PREFIX} {len(problems)} problem{'s' if len(problems) != 1 else ''}",
                "\n".join(problems) + "\n\nDetails: output/health/ on the Mac.", str(secs_to_morning(now)))
    except (RuntimeError, subprocess.TimeoutExpired) as e:   # the record above still holds the night's findings
        sys.exit(f"Health reminder not set: {str(e)[-200:]}")
    return problems


def selftest():
    import tempfile
    now = dt.datetime(2026, 12, 13, 22, 30)   # a Sunday
    listing = "\t".join(["PID", "Status", "Label"]) + "\n" + "\n".join("\t".join(r) for r in (
        ["-", "0", "com.cbrain.ok"], ["-", "1", "com.cbrain.daily-intel-wrapup"], ["123", "-15", "com.cbrain.phone-play"],
        ["-", "1", "com.cbrain.slack-intel"], ["-", "78", "com.apple.other"], ["-", "-9", "com.cbrain.killed"],
        ["-", "1", "com.cbrain.weekly-old"]))
    recent = lambda label: label != "com.cbrain.weekly-old"
    assert launchd_failures(listing, recent) == ["daily-intel-wrapup (exit 1)", "killed (exit -9)"], launchd_failures(listing, recent)
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        led, br, agents = root / "ledger", root / "briefings", root / "agents"
        led.mkdir()
        agents.mkdir()
        log = root / "job.log"
        log.write_text("x")
        with (agents / "com.cbrain.j.plist").open("wb") as f:
            plistlib.dump({"StandardErrorPath": str(log)}, f)
        assert log_recent("com.cbrain.j", dt.datetime.now(), agents) is True
        assert log_recent("com.cbrain.j", dt.datetime.now() + dt.timedelta(days=3), agents) is False, "an old log: not tonight's"
        assert log_recent("com.cbrain.none", now, agents) is True, "unknown log: reported rather than hidden"

        rows = {"mail-triage": [("2026-12-13T20:00:00", 0, False), ("2026-12-13T21:00:00", 1, False)],
                "vault-frontier": [("2026-12-11T09:00:00", 1, True)],   # older than 24 h
                "slack-intel": [("2026-12-13T21:00:00", 1, True)],
                "role-scout": [("2026-12-13T21:30:00", 0, True)]}
        for job, rs in rows.items():
            (led / f"{job}.jsonl").write_text("\n".join(json.dumps(
                {"ts": dt.datetime.fromisoformat(t).astimezone().isoformat(), "exit_code": c, "is_error": e}) for t, c, e in rs) + "\nnot json\n")
        assert ledger_failures(led, now) == {"mail-triage": 1, "role-scout": 1}, ledger_failures(led, now)

        sun = dt.date(2026, 12, 13)
        (br / "2026-12-13").mkdir(parents=True)
        w = br / "2026-12-13" / "wrapup.json"
        w.write_text(json.dumps({"offered": []}))
        assert delivery(br, sun, now, [], False) == (["wrap-up did not finish (podcasts may be missing)",
                                                      "no daily briefing that day"], "2026-12-13"), "unfinished and no reminder: both"
        assert delivery(br, sun, now, [], True) == (["no daily briefing that day"], None), "collect still running: wait"
        w.write_text('{"offered": [')
        assert delivery(br, sun, now, ["Podcasts ready (4)"], False)[0][0] == "wrap-up state unreadable"
        w.write_text(json.dumps({"offered": [], "collected_at": "x"}))
        (br / "2026-12-13.json").write_text("{}")
        assert delivery(br, sun, now, ["Health: 1 problem"], False) == ([], "2026-12-13"), "collected, reminder gone: repair"
        assert delivery(br, sun, now, ["Podcasts ready (4)"], False) == ([], None)
        assert delivery(br, sun, now, None, False) == ([], None), "Reminders unreadable: no repair on a guess"
        assert delivery(br, dt.date(2026, 12, 18), dt.datetime(2026, 12, 18, 22, 30), [], False) == ([], None), "Friday"
        assert delivery(br, dt.date(2026, 12, 14), dt.datetime(2026, 12, 14, 18, 0), [], False) == ([], None), \
            "before 19:00 the briefing may still be running"
        assert delivery(br, dt.date(2026, 12, 14), dt.datetime(2026, 12, 15, 0, 40), [], False)[0] == ["no daily briefing that day"]

        late = dt.datetime(2026, 12, 14, 0, 40)   # the Mac slept through Sunday 22:30
        assert night(late) == sun and night(now) == sun
        assert secs_to_morning(late) == 6 * 3600 + 20 * 60, "before 07:00: today's 07:00, not tomorrow's"
        assert secs_to_morning(now) == 8 * 3600 + 30 * 60

        plog = root / "play.log"
        plog.write_text("watching your own thread\nplaying x\noff: chat.db not readable\nignored a text\n")
        assert watcher_problem(plog) == "play watcher has no Full Disk Access"
        plog.write_text("off: chat.db not readable\nwatching your own thread\n")
        assert watcher_problem(plog) is None and watcher_problem(root / "none") is None

        problems, repair, keep = check(late, listing, led, br, None, plog, ["X"], {}, recent)
        assert keep == {"night": "2026-12-13", "forensics": ["X"]} and repair is None
        assert "Reminders did not answer, delivery not checked" in problems and "run-forensics: 1 issue(s) back after a fix (X)" in problems
        problems, _, _ = check(late, listing, led, br, None, plog, ["X"], {"forensics": ["X"]}, recent)
        assert not any("run-forensics" in p for p in problems), "an unchanged forensics state is not reported again"

        calls = iter([True, True, False])
        assert wait_for_collect(lambda: next(calls), lambda s: None) is False, "collect finished while waiting: check it"
        assert wait_for_collect(lambda: True, lambda s: None, limit=90) is True, "still running at the limit: report it"

        out = root / "health"
        out.mkdir()
        (out / "2026-12-12.json").write_text(json.dumps({"forensics": ["X"]}))
        (out / "2026-12-13.json").write_text(json.dumps({"forensics": ["Y"]}))
        assert previous(out, sun) == {"forensics": ["X"]}, "the record before this night, not this night's own"
    print("selftest OK")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["run"]:
        run(dry="--dry-run" in a)
    elif a == ["selftest"]:
        selftest()
    else:
        sys.exit(__doc__)
