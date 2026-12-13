# /// script
# requires-python = ">=3.10"
# ///
"""Harness upgrade scout: each weekday, check what is new against this setup and stage at most 3
improvement proposals as plans in the console, each waiting for your Go. Go builds it on its own branch.

  run                    launch the scout agent, validate its RESULT.json, stage the proposals as plans;
                         while more than 10 CHANGE_LOG entries are in use without a verdict, judge instead
  judge                  launch the verdict judge on the 5 oldest READY CHANGE_LOG entries, write its verdicts
  check <STATE_ROOT>     validate the RESULT.json one scout run wrote
  judge-check <STATE_ROOT>  validate the VERDICTS.json one judge run wrote
  brake-review           score the brake's last week against its fixed rules, stage the result as a proposal
                         (run does this once on or after each date in BRAKE_REVIEWS)
  stage <STATE_ROOT>     turn a checked RESULT.json into console plans (run does this)
  prepare <task-id>      create the task's worktree + branch upgrade/<task-id> from the checkout as it is now
                         (HEAD + a snapshot commit of uncommitted work), idempotent; print its path
  stage-claude <task-id> copy the builder's drafts from output/.runs/upgrade-<task-id>/claude/ into the worktree's .claude/
  verify <task-id>       syntax and test checks on the files the branch changed
  commit <task-id> <msg> commit everything in the worktree to the branch
  finish <task-id>       write the review page, pause the task on your Apply or Discard (needs a commit and verify OK)
  apply <task-id>        lay the built change onto your checkout as uncommitted edits (you commit)
  close <task-id> [--force]  remove the worktree and branch once applied (--force: discard it unapplied)
  pause-built            one-off: give builds finished before the review pause their Apply and Discard
  decide <task-id> <rejected|deferred|approved> [note]   record your call (the console does this)
  status                 JSON: proposals by decision, worktrees still open

Nothing here merges or commits to your branch. The built change waits for you: Apply in the console's Plans
tab (or `apply <task-id>`, then `close <task-id>`), review `git diff`, commit when you like.
Decisions live in output/harness-upgrades/decisions.jsonl; the scout reads them so a rejected idea
never comes back and a deferred one waits its week.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
REPO = SKILL.parents[3]
OUT = REPO / "output" / "harness-upgrades"
DECISIONS = OUT / "decisions.jsonl"
STATE = OUT / "state.json"
LOCK = OUT / ".lock"
TASKS = REPO / "output" / "tasks"
PLANS = REPO / "output" / "plans"
BRIEFINGS = REPO / "output" / "briefings"
FORENSICS = REPO / "output" / "run-forensics"
SESSIONS_PY = "resources/skills/workflow-ops/run-forensics/scripts/sessions.py"   # lessons ledger (run-forensics §E)
WORKTREES = Path.home() / "GitHub" / "cbrain-upgrades"
RUN_AGENT = REPO / "scripts" / "run_agent.sh"
MAX_NEW, MAX_OPEN, MIN_SEARCHED, DEFER_DAYS = 3, 5, 4, 7
CHANGE_LOG = REPO / "resources" / "skills" / "_shared" / "CHANGE_LOG.md"
SWEEP = REPO / "resources" / "skills" / "_shared" / "scripts" / "verdict_sweep.py"
MAX_READY, JUDGE_N = 10, 5   # the brake: above MAX_READY unjudged changes in use, judge JUDGE_N instead of scanning
BRAKE_REVIEWS = ("2026-11-16", "2026-11-23", "2026-11-30")   # weekly tuning of the two numbers, then they stay
SWEEP_LOG = REPO / "output" / "verdict-sweep" / "results.tsv"
VERDICTS = ("confirmed", "not confirmed", "regressed", "partial", "blocked")
REGRESSION = REPO / "resources" / "skills" / "workflow-ops" / "run-forensics" / "scripts" / "regression.py"
GUARDED = ("Charter.md", "Soul.md", "CLAUDE.md", "resources/skills/_shared/", "resources/skills/INDEX.md", "resources/models/",
           "scripts/skill_router.py", ".claude/hooks/", ".claude/agents/", ".claude/settings.json")   # a change here runs the suite
PRIVATE = ("IDENTITY.md", "employers")   # gitignored, so not in a worktree; the probes need the real persona and pack
SCOPES = ("cc-releases", "harness-research", "console-ux", "run-failures", "session-lessons")
FIELDS = ("title", "scope", "source", "finding", "current", "change", "files", "steps",
          "predicted_effect", "refuted_if", "effort", "risk", "confidence")
FORBIDDEN = ("IDENTITY.md", "employers/", "cbrain/", "output/", ".mcp.json")   # private or generated: never a proposal's target
SETUP = ["HARNESSCARD.md", "Charter.md", "resources/skills/_shared/CHANGE_LOG.md", "resources/skills/INDEX.md",
         "webapp/README.md", ".claude/settings.json"]
CLI_ENV = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
REL = lambda p: str(Path(p).relative_to(REPO))
TOOLS = ["Read", "Glob", "Grep", "Write", "WebSearch", "WebFetch", "Bash(date:*)",
         "Bash(python3 scripts/session_archive.py show:*)", "Bash(python3 scripts/session_archive.py find:*)",
         f"Bash(python3 {SESSIONS_PY} lesson:*)", f"Bash(python3 {SESSIONS_PY} lessons:*)",
         f"Bash(uv run {REL(__file__)}:*)", f"Bash(uv run {__file__}:*)"]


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


def log(msg):
    print(f"[{time.strftime('%F %T')}] {msg}", flush=True)


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def slug(text, n=40):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n].strip("-") or "upgrade"


def git(*args, cwd=REPO, check=True):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


# ---------- decisions ----------

def decisions():
    out = []
    try:
        for line in DECISIONS.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def latest():
    """The last decision per task id."""
    last = {}
    for d in decisions():
        last[d["id"]] = {**last.get(d["id"], {}), **d}
    return last


def decide(tid, decision, note=""):
    if decision not in ("proposed", "approved", "rejected", "deferred", "built", "applied", "closed", "discarded"):
        sys.exit(f"unknown decision {decision}")
    entry = {"ts": now(), "id": tid, "decision": decision}
    if note:
        entry["note"] = note[:500]
    if decision == "deferred":
        entry["until"] = time.strftime("%Y-%m-%d", time.localtime(time.time() + DEFER_DAYS * 86400))
    OUT.mkdir(parents=True, exist_ok=True)
    with DECISIONS.open("a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    d = TASKS / tid
    if decision in ("rejected", "deferred") and (d / "TASK.md").exists():
        summary = ("Rejected. Logged, so the scout won't propose it again." if decision == "rejected"
                   else f"Deferred to {entry['until']}. The scout may bring it back after that.")
        save(d / "STATUS.json", {"state": "done", "stage": "decided", "summary": summary, "updated": now()})
    return entry


def open_ids():
    return [i for i, d in latest().items() if d["decision"] in ("proposed", "approved")]


# ---------- scout ----------

def check(root):
    root = Path(root)
    if not (root / "TASK.json").is_file():
        return [f"no TASK.json in {root}"]
    result = load(root / "RESULT.json", None)
    if not isinstance(result, dict) or not isinstance(result.get("proposals"), list):
        return ['no RESULT.json: write {"searched": [...], "considered": n, "proposals": [...]}']
    task = load(root / "TASK.json", {})
    errs = []
    if len(result.get("searched") or []) < MIN_SEARCHED:
        errs.append(f"searched: list at least {MIN_SEARCHED} queries or pages you checked, across the scopes")
    cap = task.get("max_new", MAX_NEW)
    if len(result["proposals"]) > cap:
        errs.append(f"at most {cap} proposals this run, found {len(result['proposals'])}")
    seen = {slug(t) for t in task.get("closed_titles", [])}
    ready = {l["id"] for l in task.get("ready_lessons", [])}
    for i, p in enumerate(result["proposals"]):
        miss = [k for k in FIELDS if not p.get(k)]
        if miss:
            errs.append(f"proposals[{i}]: missing {', '.join(miss)}")
            continue
        if p["scope"] not in SCOPES:
            errs.append(f"proposals[{i}]: scope must be one of {SCOPES}")
        if p["effort"] not in ("S", "M", "L"):
            errs.append(f"proposals[{i}]: effort must be S, M or L")
        if p["confidence"] not in ("verified", "likely", "unsure"):
            errs.append(f"proposals[{i}]: confidence must be verified, likely or unsure")
        src = p["source"] if isinstance(p["source"], dict) else {}
        url = str(src.get("url", ""))
        if not src.get("title") or not (url.startswith("http") or (REPO / url).is_file()):
            errs.append(f"proposals[{i}]: source needs a title and a url you opened (or a repo path for run-failures)")
        if not isinstance(p["steps"], list) or not 1 <= len(p["steps"]) <= 6:
            errs.append(f"proposals[{i}]: steps is a list of 1-6 build steps")
        for f in p["files"] if isinstance(p["files"], list) else ["(files must be a list)"]:
            f = str(f)
            if f.startswith(FORBIDDEN) or ".." in f or f.startswith("/"):
                errs.append(f"proposals[{i}]: {f} is off limits (private, generated or outside the repo)")
            elif not (REPO / f).exists() and not (REPO / f).parent.is_dir() and not (
                    re.fullmatch(r"resources/skills/[a-z-]+/[a-z0-9-]+/SKILL\.md", f) and (REPO / f).parent.parent.is_dir()):
                errs.append(f"proposals[{i}]: {f} neither exists nor sits in an existing folder")
        if p["scope"] == "session-lessons" and not (
                isinstance(p.get("lessons"), list) and p["lessons"] and set(p["lessons"]) <= set(ready)):
            errs.append(f"proposals[{i}]: a session-lessons proposal lists the ready lesson ids it acts on in 'lessons'")
        if slug(p["title"]) in seen:
            errs.append(f"proposals[{i}]: '{p['title']}' was already proposed and decided; drop it")
    return errs


def scout_context():
    """What the scout reads: new briefings, current run failures, the setup, and every past decision."""
    state = load(STATE, {})
    last = state.get("last_run_date", "")
    briefings = sorted(p for p in BRIEFINGS.glob("????-??-??.json") if p.stem > last)[-3:] if BRIEFINGS.exists() else []
    if not briefings and BRIEFINGS.exists():
        briefings = sorted(BRIEFINGS.glob("????-??-??.json"))[-1:]
    reports = sorted(FORENSICS.glob("report-*.md"))[-1:] if FORENSICS.exists() else []
    issues = load(FORENSICS / "issues.json", {})
    failing = [{"code": c, "state": v.get("state"), "jobs": v.get("jobs"), "examples": (v.get("examples") or [])[:2]}
               for c, v in issues.items() if isinstance(v, dict) and v.get("state") not in ("verified", "closed")]
    titles = {}
    for d in TASKS.glob("*-upgrade-*/TASK.md") if TASKS.exists() else []:
        m = re.search(r"^title:\s*(.+)$", d.read_text(), re.M)
        titles[d.parent.name] = m.group(1).strip() if m else d.parent.name
    today = time.strftime("%Y-%m-%d")
    past = [{"title": titles.get(i, i), "decision": d["decision"], "note": d.get("note", ""), "until": d.get("until")}
            for i, d in latest().items()]
    closed = [p["title"] for p in past if p["decision"] in ("rejected", "built", "applied", "closed", "discarded", "proposed", "approved")
              or (p["decision"] == "deferred" and (p.get("until") or "") > today)]
    sessions = sorted(FORENSICS.glob("sessions-*.md"))[-1:] if FORENSICS.exists() else []
    lessons = load(FORENSICS / "lessons.json", {})
    ready = [{"id": i, "text": l["text"], "target": l["target"], "sessions": l["sessions"][:5],
              "helpful": l["helpful"], "harmful": l["harmful"], "provenance": l["provenance"]}
             for i, l in lessons.items() if l["status"] == "candidate" and len(set(l["sessions"])) >= 2
             and l["helpful"] - l["harmful"] >= 2]
    return {"briefings": [REL(p) for p in briefings], "forensics_report": [REL(p) for p in reports],
            "failing_codes": failing, "sessions_report": [REL(p) for p in sessions], "ready_lessons": ready, "setup": [f for f in SETUP if (REPO / f).exists()],
            "past_proposals": past, "closed_titles": closed}


def alive():
    try:
        os.kill(int(LOCK.read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def run():
    if alive():
        return log("previous run still alive; skipping")
    today, done = time.strftime("%Y-%m-%d"), load(STATE, {}).get("brake_reviews", {})
    due = [d for d in BRAKE_REVIEWS if d <= today and d not in done]
    if due:
        brake_review(due[-1])   # only the latest: an older missed date would score a stale week
        state = load(STATE, {})
        for d in due[:-1]:
            state.setdefault("brake_reviews", {})[d] = {"rule": "skipped", "reason": f"superseded by {due[-1]}"}
        save(STATE, state)
    ready = ready_entries()
    if len(ready) > MAX_READY:
        log(f"{len(ready)} logged changes are in use without a verdict (brake at {MAX_READY}); judging, not scanning")
        return judge(ready)
    waiting = open_ids()
    if len(waiting) >= MAX_OPEN:
        return log(f"{len(waiting)} proposals still wait for your call; no new scan until you decide some")
    OUT.mkdir(parents=True, exist_ok=True)
    LOCK.write_text(str(os.getpid()))
    try:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        root = REPO / "output" / ".runs" / f"{stamp}-harness-upgrade-scout"
        root.mkdir(parents=True)
        save(root / "TASK.json", {"run": stamp, "date": time.strftime("%Y-%m-%d"), "scopes": list(SCOPES),
                                  "max_new": min(MAX_NEW, MAX_OPEN - len(waiting)), **scout_context()})
        (root / "RESPONSE.md").write_text(
            f"# harness-upgrade-scout {stamp}\n- [ ] context read (briefings, failing codes, setup, past proposals)\n"
            "- [ ] scanned the four scopes (queries listed in RESULT.json searched)\n"
            "- [ ] every candidate checked against the setup files it would change\n"
            "- [ ] RESULT.json written (0-3 proposals)\n- [ ] upgrades.py check prints OK\n")
        prompt = (f"Read and follow resources/skills/workflow-ops/harness-upgrade-scout/SKILL.md, section Scout (a repo skill: "
                  f"open it with Read, not the Skill tool) for the task packet {REL(root)}/TASK.json. Your STATE_ROOT is "
                  f"{REL(root)}/. Finish with `uv run {REL(__file__)} check {REL(root)}` printing OK.")
        subprocess.run(["bash", str(RUN_AGENT), "harness-upgrade-scout", str(root / "RESPONSE.md"), prompt,
                        "--permission-mode", "acceptEdits", "--allowedTools", *TOOLS],
                       cwd=REPO, env=CLI_ENV, stdin=subprocess.DEVNULL)
        errs = check(root)
        staged = stage(root) if not errs else []
        log(f"{len(staged)} proposal(s) staged; check {'OK' if not errs else 'FAILED: ' + '; '.join(errs[:3])}")
        state = load(STATE, {"runs": []})
        state["runs"] = (state.get("runs", []) + [{"at": stamp, "ok": not errs, "errors": errs[:5], "staged": staged}])[-300:]
        if not errs:
            state["last_run_date"] = time.strftime("%Y-%m-%d")
        save(STATE, state)
    finally:
        LOCK.unlink(missing_ok=True)


# ---------- verdict judge (the brake's other half) ----------

def ready_entries():
    """CHANGE_LOG entries a later run already used but nobody judged, oldest first (verdict_sweep.py READY)."""
    r = subprocess.run([sys.executable, str(SWEEP), "--json", "--log", str(SWEEP_LOG)], capture_output=True, text=True)
    rows = json.loads(r.stdout)["rows"] if r.returncode == 0 else []
    return sorted((x for x in rows if x["state"] == "READY"), key=lambda x: -x["age"])


def log_entries():
    """{heading without '## ': entry text} for every CHANGE_LOG entry."""
    parts = re.split(r"^(?=## \d{4}-\d{2}-\d{2})", CHANGE_LOG.read_text(), flags=re.M)[1:]
    return {p.splitlines()[0][3:]: p for p in parts}


def judge(ready=None):
    if alive():
        return log("previous run still alive; skipping")
    pick = (ready if ready is not None else ready_entries())[:JUDGE_N]
    if not pick:
        return log("no READY change-log entries to judge")
    OUT.mkdir(parents=True, exist_ok=True)
    LOCK.write_text(str(os.getpid()))
    try:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        root = REPO / "output" / ".runs" / f"{stamp}-verdict-judge"
        root.mkdir(parents=True)
        entries = log_entries()
        save(root / "TASK.json", {"run": stamp, "date": time.strftime("%Y-%m-%d"), "change_log": REL(CHANGE_LOG),
                                  "entries": [{"heading": p["title"], "age_days": p["age"], "text": entries.get(p["title"], ""),
                                               "evidence": [e["run"] for e in p["evidence"] if e["strong"]][:5]}
                                              for p in pick]})
        (root / "RESPONSE.md").write_text(
            # no skill named in this header: verdict_sweep counts a header mention as use, and judging is not use
            f"# verdict-judge {stamp}\n- [ ] TASK.json read\n"
            "- [ ] each entry's prediction checked against the evidence runs it names\n"
            f"- [ ] VERDICTS.json written ({len(pick)} verdicts)\n- [ ] upgrades.py judge-check prints OK\n")
        prompt = (f"Read and follow resources/skills/workflow-ops/harness-upgrade-scout/SKILL.md, section Verdict judge "
                  f"(a repo skill: open it with Read, not the Skill tool) for the task packet {REL(root)}/TASK.json. "
                  f"Your STATE_ROOT is {REL(root)}/. Finish with `uv run {REL(__file__)} judge-check {REL(root)}` printing OK.")
        subprocess.run(["bash", str(RUN_AGENT), "verdict-judge", str(root / "RESPONSE.md"), prompt,
                        "--permission-mode", "acceptEdits", "--allowedTools", "Read", "Glob", "Grep", "Write",
                        "Bash(ls:*)", "Bash(grep:*)", f"Bash(uv run {REL(__file__)} judge-check:*)",
                        f"Bash(uv run {__file__} judge-check:*)"],
                       cwd=REPO, env=CLI_ENV, stdin=subprocess.DEVNULL)
        errs = judge_check(root)
        written = write_verdicts(root) if not errs else []
        log(f"{len(written)} verdict(s) written to CHANGE_LOG.md; check {'OK' if not errs else 'FAILED: ' + '; '.join(errs[:3])}")
        state = load(STATE, {"runs": []})
        state["judge_runs"] = (state.get("judge_runs", []) + [{"at": stamp, "ok": not errs, "errors": errs[:5],
                                                               "verdicts": written}])[-300:]
        save(STATE, state)
    finally:
        LOCK.unlink(missing_ok=True)


def brake_week(since):
    """The brake's numbers since a date: READY first/last, runs braked vs scanned, verdict mix, cost, overrides."""
    rows = [r.split("\t") for r in (SWEEP_LOG.read_text().splitlines()[1:] if SWEEP_LOG.exists() else [])]
    rows = [r for r in rows if r[0] >= since]
    state = load(STATE, {})
    stamp = since.replace("-", "")
    judged = [j for j in state.get("judge_runs", []) if j["at"] >= stamp]
    scans = [r for r in state.get("runs", []) if r["at"] >= stamp]
    mix = {}
    for j in judged:
        for v in j.get("verdicts", []):
            k = v.split(":")[0]
            mix[k] = mix.get(k, 0) + 1
    cost = []
    led = REPO / "output" / ".runs" / "_ledger" / "verdict-judge.jsonl"
    for line in led.read_text().splitlines() if led.exists() else []:
        e = json.loads(line)
        if e.get("ts", "")[:10] >= since:
            cost.append(e.get("cost_usd") or 0)
    # an override: your own dated verdict line below a verdict-judge line in the same entry
    overrides = sum(1 for e in log_entries().values()
                    if re.search(r"verdict-judge\):\*\*.*?^- \*\*Verdict \([\d-]+, principal\):", e, re.M | re.S))
    return {"since": since, "ready_first": int(rows[0][4]) if rows else None, "ready_last": int(rows[-1][4]) if rows else None,
            "over14_last": int(rows[-1][3]) if rows else None, "braked": len(judged), "scanned": len(scans),
            "verdicts": mix, "judged": sum(mix.values()), "cost_usd": round(sum(cost), 2), "overrides": overrides}


def brake_rule(w):
    """The tuning rules, fixed on 2026-11-09 before any data. First match wins; at most one number moves."""
    blocked = w["verdicts"].get("blocked", 0)
    if w["ready_last"] is None:
        return "keep", "No sweep rows this week (no runs): nothing to tune on.", None
    if w["overrides"] >= 3:
        return "propose-only", (f"{w['overrides']} of the judge's verdicts were overridden by you: stop write_verdicts, so the judge "
                                "writes VERDICTS.json for you to read; the numbers stay."), None
    if w["judged"] and blocked / w["judged"] >= 0.6:
        return "fix-ready", (f"{blocked}/{w['judged']} verdicts were blocked: READY counts runs that don't test the prediction. "
                             "Fix the evidence rule in verdict_sweep.py; the numbers stay."), None
    if w["braked"] >= 4 and w["ready_first"] - w["ready_last"] < 10 and JUDGE_N < 10:
        n = min(10, JUDGE_N + 3)
        return "batch", (f"The brake held on {w['braked']} runs and READY fell only {w['ready_first']} -> {w['ready_last']}: "
                         f"judge {n} per run instead of {JUDGE_N}."), ("JUDGE_N", JUDGE_N, n)
    if w["ready_last"] <= MAX_READY and w["over14_last"] >= 40 and MAX_READY > 5:
        n = max(5, MAX_READY - 5)
        return "threshold", (f"READY is within the brake ({w['ready_last']} <= {MAX_READY}) but {w['over14_last']} entries are "
                             f"over 14 days: brake at {n} instead of {MAX_READY}."), ("MAX_READY", MAX_READY, n)
    return "keep", f"READY {w['ready_first']} -> {w['ready_last']}, nothing outside the rules: keep {MAX_READY}/{JUDGE_N}.", None


def brake_review(date=None):
    """Score the week before `date` against brake_rule and stage it as a proposal: Go has the builder make the change
    (or, on keep, add the week as a verdict line on the brake entry); Reject keeps the numbers as they are."""
    date = date or time.strftime("%Y-%m-%d")
    since = time.strftime("%Y-%m-%d", time.localtime(time.mktime(time.strptime(date, "%Y-%m-%d")) - 7 * 86400))
    w = brake_week(since)
    kind, why, move = brake_rule(w)
    week = BRAKE_REVIEWS.index(date) + 1 if date in BRAKE_REVIEWS else 0
    report = OUT / f"brake-review-{date}.md"
    OUT.mkdir(parents=True, exist_ok=True)
    report.write_text(f"# Brake review {date} (week {week} of {len(BRAKE_REVIEWS)})\n\nRule: **{kind}**. {why}\n\n"
                      f"```json\n{json.dumps(w, indent=1)}\n```\n\nNumbers today: MAX_READY={MAX_READY}, JUDGE_N={JUDGE_N}. "
                      "Rules: upgrades.py brake_rule, fixed on 2026-11-09 before any data.\n")
    entry = "the 2026-11-09 verification-brake entry in resources/skills/_shared/CHANGE_LOG.md"
    line = (f"Add a dated `- **Verdict ({date}, brake review):**` line to {entry} with this week's numbers "
            f"(READY {w['ready_first']} -> {w['ready_last']}, verdicts {w['verdicts']}, ${w['cost_usd']}, {w['overrides']} overrides)")
    steps, files = [line], ["resources/skills/_shared/CHANGE_LOG.md"]
    if move:
        steps = [f"Set {move[0]} from {move[1]} to {move[2]} in upgrades.py",
                 "Update the number in harness-upgrade-scout SKILL.md (Brake and Budget lines)", line]
        files = [REL(__file__), "resources/skills/workflow-ops/harness-upgrade-scout/SKILL.md", *files]
    elif kind == "propose-only":
        steps = ["In upgrades.py judge(), stop calling write_verdicts; log the VERDICTS.json path instead",
                 "Say so in the SKILL.md Verdict judge section", line]
        files = [REL(__file__), "resources/skills/workflow-ops/harness-upgrade-scout/SKILL.md", *files]
    elif kind == "fix-ready":
        steps = ["Read the week's blocked proofs and name what READY counted that it shouldn't",
                 "Tighten the strong-evidence rule in verdict_sweep.py to exclude it", line]
        files = ["resources/skills/_shared/scripts/verdict_sweep.py", *files]
    root = REPO / "output" / ".runs" / f"{time.strftime('%Y%m%d-%H%M%S')}-brake-review"
    root.mkdir(parents=True)
    save(root / "RESULT.json", {"searched": [], "considered": 1, "proposals": [{
        "title": f"Brake review {date}: {kind}" + (f" ({move[0]} {move[1]} -> {move[2]})" if move else ""),
        "scope": "run-failures", "source": {"url": REL(report), "title": f"Brake review {date}", "date": date},
        "finding": why, "current": f"upgrades.py MAX_READY={MAX_READY}, JUDGE_N={JUDGE_N}; week: {json.dumps(w)}",
        "change": why, "files": files, "steps": steps,
        "predicted_effect": "Next week's review shows READY falling faster, or the brake released, with no more blocked share",
        "refuted_if": "Next week's review matches the same rule again with the same numbers",
        "effort": "S", "risk": "Judging more per run costs about $0.19 per entry; a lower brake pauses the scout more often",
        "confidence": "verified"}]})
    staged = stage(root)
    state = load(STATE, {})
    state.setdefault("brake_reviews", {})[date] = {"rule": kind, "week": w, "staged": staged}
    save(STATE, state)
    log(f"brake review {date}: {kind}; {REL(report)}")
    return kind


def judge_check(root):
    root = Path(root)
    task, res = load(root / "TASK.json", {}), load(root / "VERDICTS.json", None)
    if not isinstance(res, dict) or not isinstance(res.get("verdicts"), list):
        return ['no VERDICTS.json: write {"verdicts": [{"entry", "verdict", "proof", "evidence"}]}']
    want = [e["heading"] for e in task.get("entries", [])]
    got = [v.get("entry") for v in res["verdicts"] if isinstance(v, dict)]
    errs = [f"no verdict for '{h}'" for h in want if h not in got]
    errs += [f"'{h}' is not an entry of this task" for h in got if h not in want]
    errs += [f"'{h}' judged twice" for h in set(got) if got.count(h) > 1]
    for i, v in enumerate(x for x in res["verdicts"] if isinstance(x, dict)):
        if v.get("verdict") not in VERDICTS:
            errs.append(f"verdicts[{i}]: verdict must be one of {VERDICTS}")
        proof = v.get("proof")
        if not isinstance(proof, str) or not 20 <= len(proof) <= 400 or "\n" in proof:
            errs.append(f"verdicts[{i}]: proof is one line of 20-400 characters")
        ev = v.get("evidence") if isinstance(v.get("evidence"), list) else None
        if ev is None or any(not isinstance(p, str) or ".." in p or p.startswith("/") or not (REPO / p).exists() for p in ev):
            errs.append(f"verdicts[{i}]: evidence is a list of repo paths that exist")
        elif v.get("verdict") != "blocked" and not ev:
            errs.append(f"verdicts[{i}]: a {v.get('verdict')} verdict names at least one evidence path")
    return errs


def write_verdicts(root):
    """Add one dated verdict line to the end of each judged entry; verdict_sweep reads the latest line.
    Nothing else in CHANGE_LOG.md changes: the prediction and older verdicts stay as written."""
    text, today, done = CHANGE_LOG.read_text(), time.strftime("%Y-%m-%d"), []
    for v in load(Path(root) / "VERDICTS.json", {}).get("verdicts", []):
        m = re.search(rf"^## {re.escape(v['entry'])}\n.*?(?=^## \d{{4}}-|\Z)", text, re.M | re.S)
        if not m:
            continue
        ev = ", ".join(f"`{p}`" for p in v["evidence"])
        line = (f"- **Verdict ({today}, verdict-judge):** pending — blocked: {v['proof']}" if v["verdict"] == "blocked" else
                f"- **Verdict ({today}, verdict-judge):** **{v['verdict']}.** {v['proof']} Evidence: {ev}.")
        body = m.group(0).rstrip("\n")
        text = text[:m.start()] + body + "\n" + line + text[m.start() + len(body):]
        done.append(f"{v['verdict']}: {v['entry'][:70]}")
    tmp = CHANGE_LOG.with_suffix(".tmp")
    tmp.write_text(text)
    tmp.replace(CHANGE_LOG)
    return done


def stage(root):
    """Each proposal becomes a console plan, already paused on "Build it?": the case is in the done steps,
    the build is in the pending ones. tasks.py holds it until you answer."""
    root = Path(root)
    staged = []
    for n, p in enumerate(load(root / "RESULT.json", {}).get("proposals") or [], 1):
        tid = f"{time.strftime('%Y%m%d-%H%M')}-upgrade-{n}-{slug(p['title'], 30)}"
        d = TASKS / tid
        if d.exists():
            continue
        d.mkdir(parents=True)
        src, branch = p["source"], f"upgrade/{tid}"
        (d / "TASK.md").write_text(
            f"---\ntitle: {p['title'][:80]}\nkind: plan\nrunner: upgrade\ninterrogate: no\nrequested: {now()}\n---\n"
            f"## Outcome\n{p['change']}\n\n## Context\n- What's new: {p['finding']} ({src['title']}, {src['url']})\n"
            f"- Today: {p['current']}\n- Predicted effect: {p['predicted_effect']}\n- Refuted if: {p['refuted_if']}\n"
            f"- Effort {p['effort']} · risk: {p['risk']}\n\n## Constraints\nBuild on branch `{branch}` in its own worktree "
            f"(`upgrades.py prepare {tid}`). Never merge, never touch the main checkout. Files in scope: "
            f"{', '.join(p['files'])}.\n\n## Proposal\n```json\n{json.dumps(p, indent=1, ensure_ascii=False)}\n```\n")
        build = [{"id": f"s{i}", "title": str(t)[:200], "owner": "cos", "status": "pending", "checkpoint": None,
                  "note": "", "findings": []} for i, t in enumerate(p["steps"], 3)]
        k = len(build) + 3
        build += [{"id": f"s{k}", "title": "Verify, commit to the branch, write the review page", "owner": "cos",
                   "status": "pending", "checkpoint": None, "note": "", "findings": []},
                  {"id": f"s{k + 1}", "title": "Review the diff, then apply or discard it", "owner": "you",
                   "status": "pending", "checkpoint": None, "note": f"upgrades.py apply {tid} · upgrades.py close {tid}", "findings": []}]
        url = str(src["url"])
        save(d / "PLAN.json", {
            "outcome": p["change"],
            "deliverable": {"shape": f"The change on branch {branch}, verified, with a review page (diff, checks, merge and discard commands)",
                            "path": f"output/plans/{tid}.md"},
            "estimate": {"minutes": {"S": 10, "M": 25, "L": 60}[p["effort"]], "web_calls": 2},
            "sources_planned": [f"{'web' if url.startswith('http') else 'repo'}: {src['title']}", *[f"repo: {f}" for f in p["files"]]],
            "steps": [
                {"id": "s1", "title": f"What's new: {src['title']}"[:200], "owner": "researcher", "status": "done", "checkpoint": None,
                 "note": f"Today: {p['current']}"[:600],
                 "findings": [{"text": p["finding"], "confidence": p["confidence"], "sources": [url]}]},
                {"id": "s2", "title": "Why it pays off here, and how it could fail", "owner": "analyst", "status": "done", "checkpoint": None,
                 "note": f"Effort {p['effort']}. Risk: {p['risk']}"[:600],
                 "findings": [{"text": f"Predicted: {p['predicted_effect']}", "confidence": "likely", "sources": []},
                              {"text": f"Refuted if: {p['refuted_if']}", "confidence": "likely", "sources": []}]},
                *build],
            "receipts": [{"kind": "web" if url.startswith("http") else "repo", "ref": url, "label": src["title"][:80], "used_in": ["s1"]}],
            "interrogation": [],
            "updated": now()})
        save(d / "STATUS.json", {"state": "needs_input", "stage": "plan", "updated": now(),
                                 "question": f"Build it on branch {branch}? {p['predicted_effect']}"[:400],
                                 "options": ["Go", "Reject", "Defer a week"]})
        decide(tid, "proposed", p["title"])
        for lid in p.get("lessons") or []:
            subprocess.run([sys.executable, str(REPO / SESSIONS_PY), "lesson", "mark", lid, "proposed", "--ref", tid], cwd=REPO)
        staged.append(tid)
    return staged


# ---------- build ----------

def meta(tid):
    d = TASKS / tid
    if not re.fullmatch(r"[0-9]{8}-[0-9]{4}-upgrade-[a-z0-9-]+", tid) or not (d / "TASK.md").exists():
        sys.exit(f"no upgrade task {tid}")
    return d, load(d / "upgrade.json", {})


def prepare(tid):
    """Worktree on branch upgrade/<tid>, based on the checkout as it is now: HEAD plus a snapshot commit of
    your uncommitted and untracked (not ignored) files, so the builder sees the setup you actually run."""
    d, m = meta(tid)
    wt = WORKTREES / tid
    if not wt.is_dir():
        WORKTREES.mkdir(parents=True, exist_ok=True)
        head = git("rev-parse", "HEAD")
        git("worktree", "add", "-q", "-b", f"upgrade/{tid}", str(wt), head)
        for f in git("ls-files", "-m", "-o", "--exclude-standard").splitlines():
            src, dst = REPO / f, wt / f
            if src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        for f in git("ls-files", "-d").splitlines():
            (wt / f).unlink(missing_ok=True)
        git("add", "-A", cwd=wt)
        if git("diff", "--cached", "--name-only", cwd=wt):
            git("commit", "-q", "--no-verify", "-m", f"base: working-tree snapshot {now()}", cwd=wt)
        m = {"branch": f"upgrade/{tid}", "worktree": str(wt), "head": head, "base": git("rev-parse", "HEAD", cwd=wt),
             "base_branch": git("branch", "--show-current"), "created": now()}
        save(d / "upgrade.json", m)
    return str(wt)


def apply(tid):
    """Lay the branch's change (snapshot → tip) onto the main checkout as uncommitted edits. Never commits."""
    d, m = meta(tid)
    if latest().get(tid, {}).get("decision") != "built":
        sys.exit("only a built upgrade can be applied")
    patch = subprocess.run(["git", "diff", "--binary", m["base"], m["branch"]], cwd=REPO, capture_output=True).stdout
    r = subprocess.run(["git", "apply", "--check", "-"], cwd=REPO, input=patch, capture_output=True)
    if r.returncode:
        sys.exit(f"does not apply cleanly (the files changed since the snapshot):\n{r.stderr.decode().strip()}\n"
                 f"Look at it with: git diff {m['base'][:10]} {m['branch']}\n"
                 f"Discard it with: uv run {REL(__file__)} close {tid} --force")
    subprocess.run(["git", "apply", "-"], cwd=REPO, input=patch, check=True)
    decide(tid, "applied")
    return git("diff", "--stat", m["base"], m["branch"])


def changed(tid):
    _, m = meta(tid)
    wt = m.get("worktree")
    if not wt or not Path(wt).is_dir():
        sys.exit(f"no worktree for {tid}: run prepare first")
    # --no-renames: a renamed file is listed under its old name too, so the hook-test freeze sees it
    files = set(git("diff", "--name-only", "--no-renames", m["base"], cwd=wt).splitlines())
    files |= {line[3:] for line in git("status", "--porcelain", "--no-renames", "--untracked-files=all", cwd=wt).splitlines()}
    return Path(wt), m, sorted(f for f in files if f)


def stage_claude(tid):
    """Claude Code refuses Write/Edit under any .claude/ in a headless run, and allow rules don't lift that.
    So the builder drafts in STATE_ROOT/claude/<path under .claude> and this copies the drafts into the
    worktree only. All or nothing: a symlink or a target outside .claude/ refuses the whole batch."""
    wt, _, _ = changed(tid)
    src, dst = REPO / "output" / ".runs" / f"upgrade-{tid}" / "claude", (wt / ".claude").resolve()
    pairs = []
    for f in sorted(p for p in src.rglob("*") if p.is_file() or p.is_symlink()):
        target = (dst / f.relative_to(src)).resolve()
        if f.is_symlink() or not target.is_relative_to(dst):
            sys.exit(f"refused, nothing staged: {f.relative_to(src)} leaves the worktree's .claude/")
        pairs.append((f, target))
    if not pairs:
        sys.exit(f"nothing to stage in {src}")
    for f, target in pairs:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, target)   # not copy2: an existing hook keeps its mode
    return [str(t.relative_to(dst.parent)) for _, t in pairs]


def verify(tid):
    wt, m, files = changed(tid)
    errs = [] if files else ["the branch changes nothing yet"]
    for f in files:
        p = wt / f
        if f.startswith(FORBIDDEN):
            errs.append(f"{f}: off limits for an upgrade")
        # Existing hook tests are what verify judges the branch by; a branch may add a test, never edit or drop one.
        if f.startswith(".claude/hooks/tests/") and not subprocess.run(
                ["git", "cat-file", "-e", f"{m['base']}:{f}"], cwd=wt, capture_output=True).returncode:
            errs.append(f"{f}: existing hook tests are frozen for upgrades; the principal changes them in the checkout")
        if not p.is_file():
            continue   # deleted
        if p.suffix == ".py":
            r = subprocess.run([sys.executable, "-m", "py_compile", str(p)], capture_output=True, text=True)
            errs += [f"{f}: {r.stderr.strip()[-300:]}"] if r.returncode else []
        elif p.suffix == ".sh":
            r = subprocess.run(["bash", "-n", str(p)], capture_output=True, text=True)
            errs += [f"{f}: {r.stderr.strip()[-300:]}"] if r.returncode else []
        elif p.suffix == ".json":
            try:
                json.loads(p.read_text())
            except ValueError as e:
                errs.append(f"{f}: invalid JSON ({e})")
        if p.name == "SKILL.md":
            sid = re.search(r"^id:\s*(\S+)", p.read_text(), re.M)
            if not sid:
                errs.append(f"{f}: frontmatter has no id")
            elif f"/{p.parent.name}/SKILL.md" not in (wt / "resources/skills/INDEX.md").read_text():
                errs.append(f"{f}: not in resources/skills/INDEX.md (a skill missing from the index is invisible)")
    tests = sorted({t for f in files if f.startswith(".claude/hooks/") for t in (wt / ".claude/hooks/tests").glob("*.test.sh")})
    for t in tests:
        r = subprocess.run(["bash", str(t)], cwd=wt, capture_output=True, text=True, timeout=300,
                           env={**os.environ, "CLAUDE_PROJECT_DIR": str(wt)})
        if r.returncode:
            errs.append(f"{t.relative_to(wt)} failed: {(r.stdout + r.stderr).strip()[-400:]}")
    reg = regress(wt, m, files) if not errs and any(f.startswith(GUARDED) for f in files) else None
    errs += reg["errors"] if reg else []
    d, m = meta(tid)
    m["verify"] = {"at": now(), "ok": not errs, "errors": errs[:20], "files": files, "tests": [str(t.relative_to(wt)) for t in tests]}
    if reg:
        m["regression"] = reg
    save(d / "upgrade.json", m)
    return errs


def passes(tsv):
    """{probe: passed pass^k} from one regression.py results file, and the model it ran on."""
    runs, model = {}, ""
    for row in Path(tsv).read_text().splitlines()[1:]:
        c = row.split("\t")
        runs.setdefault(c[0], []).append(c[3] == "1")
        model = c[9] if len(c) > 9 else model
    k = load(REGRESSION.parent.parent / "evals" / "regression.json", {}).get("k", 3)
    return {p: all(o) and len(o) >= k for p, o in runs.items()}, model


def regress(wt, m, files):
    """Regression suite (pass^k) on the branch, against the latest run on your checkout: a probe that passes
    there must pass here (change-manifest "Preserves"). Cached by the changed files' content, so finish's
    re-verify of the same change does not pay for a second run (~3 min, ~$2)."""
    key = hashlib.sha256("".join(f + ((wt / f).read_text(errors="ignore") if (wt / f).is_file() else "")
                                 for f in files).encode()).hexdigest()[:16]
    if (m.get("regression") or {}).get("key") == key:
        return m["regression"]
    base = sorted((REPO / "output" / "regression").glob("*.tsv"))
    if not base:
        return {"key": key, "errors": ["regression: no baseline on your checkout; run regression.py there first"]}
    for name in PRIVATE:
        if (REPO / name).exists() and not (wt / name).exists():
            (wt / name).symlink_to(REPO / name)
    out = wt / "output" / "regression"
    before = set(out.glob("*.tsv"))
    try:
        # the builder's own job variables would hold the probes to its write scopes, unlike the baseline run
        env = {k: v for k, v in CLI_ENV.items() if not k.startswith("CBRAIN_") and k != "CLAUDE_PROJECT_DIR"}
        subprocess.run([sys.executable, str(wt / REGRESSION.relative_to(REPO))], cwd=wt, env=env,
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1500)
    except subprocess.TimeoutExpired:
        return {"key": key, "errors": ["regression: the suite ran past 25 minutes"]}
    new = sorted(set(out.glob("*.tsv")) - before)
    if not new:
        return {"key": key, "errors": ["regression: the suite wrote no results (circuit breaker open?)"]}
    after, model = passes(new[-1])
    ref = next((t for t in reversed(base) if passes(t)[1] == model), base[-1])
    lost = [p for p, ok in passes(ref)[0].items() if ok and not after.get(p)]
    return {"key": key, "at": now(), "results": str(new[-1]), "baseline": REL(ref), "pass": after,
            "errors": [f"regression: {p} passes pass^k on your checkout ({ref.name}) and fails on the branch ({new[-1]})"
                       for p in lost]}


def commit(tid, msg):
    wt, m, files = changed(tid)
    if not files:
        sys.exit("nothing to commit")
    git("add", "-A", cwd=wt)
    if git("diff", "--cached", "--name-only", cwd=wt):
        git("commit", "-q", "-m", msg.strip(), cwd=wt)   # no trailer: commits show the principal only (commit_guard.py)
    return git("rev-parse", "--short", "HEAD", cwd=wt)


def review_status(m, report):
    """The pause after a build. tasks.py carries out your Apply or Discard, with no agent."""
    return {"state": "needs_input", "stage": "review", "updated": now(), "report": report,
            "question": f"Built on {m['branch']}, checks OK. Read the review page, then Apply or Discard.",
            "summary": f"Built on {m['branch']}, checks OK. Review the diff, then apply or discard.",
            "options": ["Apply", "Discard"]}


def finish(tid):
    wt, m, _ = changed(tid)
    if git("status", "--porcelain", cwd=wt):
        sys.exit("uncommitted changes in the worktree: commit them first")
    if git("rev-parse", "HEAD", cwd=wt) == m["base"]:
        sys.exit("no commit on the branch yet")
    errs = verify(tid)
    if errs:
        sys.exit("verify failed:\n" + "\n".join(errs))
    d, m = meta(tid)
    notes = REPO / "output" / ".runs" / f"upgrade-{tid}" / "NOTES.md"
    title = re.search(r"^title:\s*(.+)$", (d / "TASK.md").read_text(), re.M).group(1).strip()
    stat = git("diff", "--stat", m["base"], "HEAD", cwd=wt)
    diff = git("diff", m["base"], "HEAD", cwd=wt).splitlines()
    cut = len(diff) > 600
    v = m["verify"]
    page = PLANS / f"{tid}.md"
    PLANS.mkdir(parents=True, exist_ok=True)
    page.write_text(
        f"---\ntype: upgrade-review\ndate: {time.strftime('%Y-%m-%d')}\nbranch: {m['branch']}\n---\n\n# {title}\n\n"
        f"Built on `{m['branch']}` from a snapshot of your checkout ({m.get('base_branch') or 'detached'} at "
        f"`{m.get('head', m['base'])[:10]}` plus uncommitted work). Nothing is applied yet.\n\n"
        f"## What changed and why\n{notes.read_text().strip() if notes.is_file() else '(no notes)'}\n\n"
        f"## Checks\n{'OK' if v['ok'] else 'FAILED'}: {len(v['files'])} file(s) checked"
        + (f"; tests run: {', '.join(v['tests'])}" if v["tests"] else "; no hook tests touched") + "\n\n"
        f"## Your call\n**Apply** or **Discard** on this plan in the console's Plans tab, or in a terminal:\n\n"
        f"- Apply: `uv run {REL(__file__)} apply {tid}` (uncommitted edits in your checkout; review with `git diff`, "
        f"commit when you like), then `uv run {REL(__file__)} close {tid}`\n"
        f"- Discard: `uv run {REL(__file__)} close {tid} --force`\n"
        f"- Look first: `git diff {m['base'][:10]} {m['branch']}` or `cd {wt}`\n\n"
        f"## Diff\n```\n{stat}\n```\n\n```diff\n" + "\n".join(diff[:600]) + ("\n… (cut at 600 lines)" if cut else "") + "\n```\n")
    save(d / "STATUS.json", review_status(m, REL(page)))
    decide(tid, "built")
    return REL(page)


def pause_built():
    """One-off: builds finished while finish() still ended on done get the review pause."""
    moved = []
    for tid, x in latest().items():
        d = TASKS / tid
        st = load(d / "STATUS.json", {})
        if x["decision"] == "built" and st.get("state") == "done" and st.get("stage") == "built":
            save(d / "STATUS.json", review_status(load(d / "upgrade.json", {}), st.get("report")))
            moved.append(tid)
    return moved


def close(tid, force=False):
    d, m = meta(tid)
    wt = m.get("worktree")
    if wt and Path(wt).is_dir():
        git("worktree", "remove", *(["--force"] if force else []), wt)
    applied = any(x["id"] == tid and x["decision"] == "applied" for x in decisions())
    if m.get("branch") and git("branch", "--list", m["branch"]):
        if not (applied or force):
            sys.exit(f"worktree removed; branch {m['branch']} kept because it was never applied. apply it, or close --force to discard.")
        git("branch", "-D", m["branch"])
    decide(tid, "closed" if applied else "discarded")
    st = load(d / "STATUS.json", {})
    if st.get("stage") == "review":   # the pause ends here, from the console or a terminal alike
        save(d / "STATUS.json", {"state": "done", "stage": "applied" if applied else "discarded", "updated": now(),
                                 "report": st.get("report"),
                                 "summary": "Applied to your checkout as uncommitted edits. Review with git diff, commit when you like."
                                 if applied else "Discarded. Worktree and branch removed, nothing applied."})


def status():
    last = latest()
    by = {}
    for i, d in last.items():
        by.setdefault(d["decision"], []).append(i)
    open_wt = [p.name for p in WORKTREES.iterdir() if p.is_dir()] if WORKTREES.exists() else []
    return {"running": alive(), "last_run": (load(STATE, {"runs": []}).get("runs") or [None])[-1],
            "by_decision": by, "worktrees": open_wt}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["run"]:
        run()
    elif a[:1] == ["check"] and len(a) == 2:
        e = check(a[1])
        print("OK" if not e else "\n".join(e))
        sys.exit(1 if e else 0)
    elif a[:1] == ["judge"]:
        judge()
    elif a[:1] == ["brake-review"] and len(a) <= 2:
        brake_review(a[1] if len(a) == 2 else None)
    elif a[:1] == ["judge-check"] and len(a) == 2:
        e = judge_check(a[1])
        print("OK" if not e else "\n".join(e))
        sys.exit(1 if e else 0)
    elif a[:1] == ["stage"] and len(a) == 2:
        e = check(a[1])
        print("\n".join(stage(a[1])) if not e else "\n".join(e))
        sys.exit(1 if e else 0)
    elif a[:1] == ["prepare"] and len(a) == 2:
        print(prepare(a[1]))
    elif a[:1] == ["stage-claude"] and len(a) == 2:
        print("\n".join(stage_claude(a[1])))
    elif a[:1] == ["verify"] and len(a) == 2:
        e = verify(a[1])
        print("OK" if not e else "\n".join(e))
        sys.exit(1 if e else 0)
    elif a[:1] == ["commit"] and len(a) == 3:
        print(commit(a[1], a[2]))
    elif a[:1] == ["finish"] and len(a) == 2:
        print(finish(a[1]))
    elif a[:1] == ["apply"] and len(a) == 2:
        print(apply(a[1]))
    elif a[:1] == ["close"] and len(a) in (2, 3):
        close(a[1], force=a[2:] == ["--force"])
    elif a[:1] == ["pause-built"]:
        print("\n".join(pause_built()) or "nothing to move")
    elif a[:1] == ["decide"] and len(a) in (3, 4):
        print(json.dumps(decide(a[1], a[2], a[3] if len(a) == 4 else "")))
    elif a[:1] == ["status"]:
        print(json.dumps(status(), indent=1, ensure_ascii=False))
    else:
        sys.exit(__doc__)
