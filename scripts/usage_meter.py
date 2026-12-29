#!/usr/bin/env python3
"""Usage meter: which scheduled jobs spend money on output you never act on?

  usage_meter.py report [--days N]   per job: runs, cost, use signals (default 14 days); writes output/usage/<date>.json
  usage_meter.py selftest            the counting rules on fake inputs

A job counts as used in the window when any recorded action of yours points at it:
  phone      an answer on the Reminders list Decisions (output/phone-decisions/decisions.jsonl: role, upgrade, idea)
  ticks      the evening podcast pick ticked by you (output/briefings/<date>/wrapup.json, picked_how "ticked")
  plays      a podcast played on the Mac from the phone (output/phone-play/plays.jsonl)
  decisions  mail-triage decisions, idea research tasks, upgrade decisions you made
  typed      the job named in text you typed in a Claude session (only your own words, never tool output)
A run without a use signal is not proof of no use: Obsidian reads leave no trace. That is why the 07:00 reminder
only names the jobs and leaves the call to you. Jobs you start yourself, and jobs that only feed other jobs, are not
measured. wrapup.py adds the line `unused_line()` to Sunday's 07:00 reminder.
"""
import collections
import datetime as dt
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "output"
LEDGER = OUT / ".runs" / "_ledger"
sys.path.insert(0, str(REPO / "scripts"))

# jobs you start yourself or that only feed another job; slack-* is down for a subscription reason
EXEMPT = {"bender", "phone-capture", "phone-ask", "work-triage", "work-runner", "researcher", "researcher-deep", "plan-runner", "harness-upgrader", "topic-builder",
          "verdict-judge", "vault-frontier", "slack-intel", "slack-fetch"}
GROUP = {"briefing-podcast": "daily-intel"}   # the podcast is part of the briefing's use
TYPED = {   # words you would type when you act on the job's output
    "daily-intel": r"\bbriefing|\bpodcast|daily.intel",
    "meeting-prep": r"meeting.prep|prep (for|before) (the|my) meeting|Meetings-Index",
    "client-news": r"client.news",
    "idea-engine": r"idea.engine|Ideas\.base|cbrain/Ideas|(the|my|new|open) ideas\b",
    "role-scout": r"role.scout|(open|new|the) roles\b|job (posting|ad)s?\b",
    "mail-triage": r"mail.triage|triaged? (mail|inbox)|reply drafts?|(answer|reply to) (the|this|that) mail",
    "harness-upgrade-scout": r"harness upgrade|upgrade propos",
    "linkedin-viral": r"linkedin",
    "ng-letters": r"andrew ng|the batch",
    "substack-watch": r"substack",
    "blog-link": r"blog.watch|blog signals|Blogs\.base",
    "blog-watch": r"blog.watch|Blogs\.base",
    "drive-observer": r"drive.observer|observer report",
    "nlm-distill": r"notebooklm|notebook lm",
}


def jsonl(path):
    try:
        lines = path.read_text(errors="ignore").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def day_of(ts):
    """YYYY-MM-DD in local time from an ISO timestamp (Z or offset or naive)."""
    try:
        t = dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return ""
    return (t.astimezone() if t.tzinfo else t).date().isoformat()


def runs(ledger, since):
    """{job: [runs, cost]} from the run ledger."""
    out = collections.defaultdict(lambda: [0, 0.0])
    for f in ledger.glob("*.jsonl") if ledger.is_dir() else []:
        job = GROUP.get(f.stem, f.stem)
        for e in jsonl(f):
            if day_of(e.get("ts", "")) >= since:
                out[job][0] += 1
                out[job][1] += float(e.get("cost_usd") or 0)
    return dict(out)


def recorded(out, since):
    """{job: count} of recorded actions from the state files."""
    use = collections.Counter()
    for e in jsonl(out / "phone-decisions" / "decisions.jsonl"):
        if day_of(e.get("ts", "")) >= since:
            use[{"role": "role-scout", "upgrade": "harness-upgrade-scout", "idea": "idea-engine"}.get(
                str(e.get("key", "")).split(":")[0], "other")] += 1
    for w in (out / "briefings").glob("????-??-??/wrapup.json"):
        if w.parent.name >= since and "ticked" == json.loads(w.read_text() or "{}").get("picked_how"):
            use["daily-intel"] += 1
    use["daily-intel"] += sum(1 for e in jsonl(out / "phone-play" / "plays.jsonl") if day_of(e.get("ts", "")) >= since)
    try:
        mail = json.loads((out / "mail-triage" / "decisions.json").read_text())
        use["mail-triage"] += sum(1 for d in mail.values() if day_of(d.get("at", "")) >= since)
    except (OSError, ValueError, AttributeError):
        pass
    use["harness-upgrade-scout"] += sum(1 for e in jsonl(out / "harness-upgrades" / "decisions.jsonl")
                                        if day_of(e.get("ts", "")) >= since and e.get("decision") != "proposed")
    for t in (out / "tasks").glob("*-deeper-*") if (out / "tasks").is_dir() else []:
        if f"{t.name[:4]}-{t.name[4:6]}-{t.name[6:8]}" >= since:
            use["idea-engine"] += 1
    return use


def typed_text(raw):
    """What a person typed in one transcript: user messages that are not tool results or harness meta."""
    out = []
    for line in raw.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("type") != "user" or e.get("isMeta") or e.get("isCompactSummary"):
            continue
        c = (e.get("message") or {}).get("content")
        if isinstance(c, str):
            out.append(c)
        elif isinstance(c, list):
            out += [b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text"]
    text = "\n".join(t for t in out if not t.startswith("This session is being continued"))   # a compaction summary
    return re.sub(r"<(system-reminder|ide_[a-z_]+|command-[a-z-]+|local-command-[a-z]+|pasted_content)\b[^>]*>.*?</\1\b[^>]*>", "",
                  text, flags=re.S)


def typed(sessions, since):
    """{job: sessions} whose typed text names the job. `sessions` yields (start date, transcript text)."""
    use = collections.Counter()
    for day, raw in sessions:
        if day < since:
            continue
        text = typed_text(raw)
        for job, rx in TYPED.items():
            use[job] += bool(re.search(rx, text, re.I))
    return use


def human_sessions():
    import session_archive
    for e in session_archive.current():
        if e.get("origin") == "human":
            try:
                yield (e.get("started") or "")[:10], session_archive.read_stored(e)
            except OSError:
                continue


def measure(days=14, now=None, ledger=LEDGER, out=OUT, sessions=None):
    since = ((now or dt.datetime.now()) - dt.timedelta(days=days)).date().isoformat()
    spend, use = runs(ledger, since), recorded(out, since)
    use.update(typed(human_sessions() if sessions is None else sessions, since))
    rows = []
    for job, (n, cost) in sorted(spend.items(), key=lambda x: -x[1][1]):
        if job in EXEMPT:
            continue
        rows.append({"job": job, "runs": n, "cost_usd": round(cost, 2), "use": use.get(job, 0),
                     "measured": job in TYPED})
    return {"since": since, "days": days, "jobs": rows}


def unused_line(m):
    """The 07:00 reminder line: measured jobs that ran but were never used, costliest first."""
    idle = [r for r in m["jobs"] if r["measured"] and r["runs"] and not r["use"]]
    if not idle:
        return None
    names = ", ".join(f"{r['job']} (${r['cost_usd']:.0f})" for r in idle[:3]) + (f" +{len(idle) - 3} more" if len(idle) > 3 else "")
    return f"No recorded use in {m['days']} days: {names}. Pause any? (VS Code: usage meter)"


def selftest():
    import tempfile
    now = dt.datetime(2026, 12, 13, 21, 0)
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        led = out / ".runs" / "_ledger"
        led.mkdir(parents=True)
        def put(job, *rows):
            (led / f"{job}.jsonl").write_text("\n".join(json.dumps({"ts": ts, "cost_usd": c}) for ts, c in rows) + "\n")
        put("meeting-prep", ("2026-12-10T08:00:00Z", 3.0), ("2026-12-12T08:00:00Z", 2.5), ("2026-11-01T08:00:00Z", 9))
        put("client-news", ("2026-12-11T08:00:00Z", 1.2))
        put("daily-intel", ("2026-12-12T16:30:00Z", 2.0))
        put("briefing-podcast", ("2026-12-12T17:00:00Z", 0.5))
        put("idea-engine", ("2026-12-12T17:35:00Z", 0.7))
        put("role-scout", ("2026-12-12T18:05:00Z", 0.4))
        put("bender", ("2026-12-12T14:00:00Z", 0.3))
        put("new-job", ("2026-12-12T14:00:00Z", 0.1))
        (out / "phone-decisions").mkdir()
        (out / "phone-decisions" / "decisions.jsonl").write_text(
            json.dumps({"ts": "2026-12-12T21:45:00", "key": "idea:x", "answer": "no"}) + "\n" +
            json.dumps({"ts": "2026-11-12T21:45:00", "key": "role:y", "answer": "yes"}) + "\n")
        (out / "phone-play").mkdir()
        (out / "phone-play" / "plays.jsonl").write_text(json.dumps({"ts": "2026-12-13T07:10:00", "file": "a.m4a"}) + "\n")
        sessions = [
            ("2026-12-12", "\n".join(json.dumps(x) for x in (
                {"type": "user", "message": {"content": "check the client news brief for tomorrow"}},
                {"type": "user", "message": {"content": [{"type": "tool_result", "content": "Meetings-Index and roles"}]}},
                {"type": "user", "isMeta": True, "message": {"content": "meeting prep"}},
                {"type": "user", "message": {"content": "<system-reminder>roles linkedin</system-reminder>ok"}},
                {"type": "user", "isCompactSummary": True, "message": {"content": "the open roles and meeting prep"}},
                {"type": "user", "message": {"content": "This session is being continued: the open roles"}},
                {"type": "user", "message": {"content": "see <pasted_content id=\"a1\">meeting prep, open roles</pasted_content id=\"a1\">"}}))),
            ("2026-11-20", json.dumps({"type": "user", "message": {"content": "meeting prep please"}}))]
        m = measure(14, now, led, out, sessions)
        by = {r["job"]: r for r in m["jobs"]}
        assert "bender" not in by and "briefing-podcast" not in by, "exempt and grouped jobs are not rows"
        assert by["daily-intel"]["runs"] == 2 and by["daily-intel"]["use"] == 1, by["daily-intel"]
        assert by["meeting-prep"] == {"job": "meeting-prep", "runs": 2, "cost_usd": 5.5, "use": 0, "measured": True}
        assert by["client-news"]["use"] == 1, "typed words count"
        assert by["role-scout"]["use"] == 0, "tool output, meta and reminders are not your words; old answers fall out"
        assert by["idea-engine"]["use"] == 1 and by["new-job"]["measured"] is False
        assert unused_line(m) == "No recorded use in 14 days: meeting-prep ($6), role-scout ($0). Pause any? (VS Code: usage meter)", unused_line(m)
        assert unused_line({"days": 14, "jobs": []}) is None
    print("selftest OK")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["report"]:
        days = int(a[a.index("--days") + 1]) if "--days" in a else 14
        m = measure(days)
        (OUT / "usage").mkdir(parents=True, exist_ok=True)
        (OUT / "usage" / f"{dt.date.today().isoformat()}.json").write_text(json.dumps(m, indent=1))
        for r in m["jobs"]:
            print(f"{r['job']:<24} {r['runs']:>4} runs  ${r['cost_usd']:>7.2f}  use {r['use']:>3}" + ("" if r["measured"] else "  (no signal defined)"))
        print(unused_line(m) or "every measured job has recorded use")
    elif a == ["selftest"]:
        selftest()
    else:
        sys.exit(__doc__)
