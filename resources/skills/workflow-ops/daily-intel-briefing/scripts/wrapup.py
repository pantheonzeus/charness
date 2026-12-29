#!/usr/bin/env python3
"""Evening wrap-up and breakfast delivery for the daily-intel podcasts, through Apple Reminders (iCloud).

  wrapup.py offer <YYYY-MM-DD> [--dry-run]    after the evening briefing: the day's topics as a Reminders list
                                              "Go deeper", plus an alert at PICK_AT to tick up to 4 of them
  wrapup.py collect <YYYY-MM-DD|latest> [--dry-run]
                                              (latest = tonight's offer, or last night's before noon) read the ticks (none ticked: the first 4), make NotebookLM episodes
                                              for those topics only, copy the audio to iCloud Drive, then `morning`
  wrapup.py morning <YYYY-MM-DD> [--in MIN] [--dry-run]
                                              one reminder in list "Jarvis" that alerts on the phone at MORNING_AT
                                              (or in MIN minutes): episode list, NotebookLM links, counts

Why Reminders: the Mac sleeps at breakfast, so anything it sends then arrives late (2026-12-07..11: 08:46-11:17).
A reminder created the evening before fires from iCloud on the phone at the set time, Mac asleep or not.
What leaves the Mac: the day's public topic titles and NotebookLM links (public research, your call 2026-10-31),
each text through scripts/outbound_gate.py (public mode); a flagged text goes out as a count only. Employer
content goes out as counts only. Audio: the episode m4a files, and the briefing mp3 only when its script passes the
gate. The "Go deeper" list belongs to this script: `offer` clears it each evening.
"""
import collections
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parents[4]
BRIEFINGS = REPO / "output" / "briefings"
ICLOUD = Path.home() / "Library" / "Mobile Documents" / "com~apple~CloudDocs" / "Jarvis" / "Podcasts"
sys.path.insert(0, str(REPO / "scripts"))
import outbound_gate  # noqa: E402

PICK_LIST, MAIN_LIST = "Go deeper", "Jarvis"
PICK_AT, MORNING_AT = (20, 30), (7, 0)   # local time: the evening pick alert, the breakfast alert
MAX_PICKS, KEEP_DAYS = 4, 7
PICK_PROMPT = "Tick up to 4 topics for tomorrow's podcasts"

# AppleScript gets every value as an argument, never spliced into the script text.
AS_RESET = """on run argv
tell application "Reminders"
  if not (exists list (item 1 of argv)) then make new list with properties {name:(item 1 of argv)}
  delete (every reminder of list (item 1 of argv) whose name starts with (item 2 of argv))
end tell
end run"""
AS_ADD = """on run argv
tell application "Reminders"
  if not (exists list (item 1 of argv)) then make new list with properties {name:(item 1 of argv)}
  set props to {name:(item 2 of argv), body:(item 3 of argv)}
  set r to make new reminder at end of list (item 1 of argv) with properties props
  if (item 4 of argv) is not "" then set remind me date of r to (current date) + ((item 4 of argv) as integer)
end tell
end run"""
AS_DONE = """on run argv
tell application "Reminders"
  if not (exists list (item 1 of argv)) then return ""
  set AppleScript's text item delimiters to linefeed
  return (name of every reminder of list (item 1 of argv) whose completed is true) as text
end tell
end run"""
# Background jobs may not list iCloud Drive (macOS privacy), Finder may: old days go to the Trash through Finder.
AS_PRUNE = """on run argv
set n to 0
tell application "Finder"
  set src to folder ((POSIX file (item 1 of argv)) as alias)
  repeat with f in ((every folder of src) as alias list)
    set d to name of f
    set isDay to (count of d) is 10 and character 5 of d is "-" and character 8 of d is "-"
    if isDay then
      repeat with i in {1, 2, 3, 4, 6, 7, 9, 10}
        if "0123456789" does not contain (character i of d) then set isDay to false
      end repeat
    end if
    if isDay and d < (item 2 of argv) then
      delete f
      set n to n + 1
    end if
  end repeat
end tell
return n
end run"""


def osa(script, *args):
    # a cold Reminders under launchd once took over 60 s (2026-12-13 21:35), and the run lost its 07:00 reminder
    r = subprocess.run(["osascript", "-e", script, *args], capture_output=True, text=True, timeout=180)
    if r.returncode:
        raise RuntimeError(f"osascript: {r.stderr.strip()[-300:]}")
    return r.stdout.strip()


def secs_until(hm, day=None, now=None):
    """Seconds from now to hh:mm on `day` (default today); 60 when that time has passed."""
    now = now or dt.datetime.now()
    at = dt.datetime.combine(day or now.date(), dt.time(*hm))
    return max(60, int((at - now).total_seconds()))


def next_workday(date):
    d = dt.date.fromisoformat(date) + dt.timedelta(days=1)
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def briefing(date):
    return json.loads((BRIEFINGS / f"{date}.json").read_text())


def clean(text):
    """Public text as-is, or None when the outbound gate flags it."""
    return None if outbound_gate.scan(text, public=True) else text


def offered(b):
    """One line per learn pack: '<n>. <section>: <episode title>' (gate-flagged: section title only)."""
    titles = {s["id"]: s["title"] for s in b["sections"]}
    out = []
    for n, p in enumerate(b.get("learn") or [], 1):
        sec = titles.get(p["section"], p["section"])
        name = clean(f"{n}. {sec}: {p['title']}") or clean(f"{n}. {sec}") or f"{n}. Topic {n}"
        out.append({"n": n, "section": p["section"], "name": name[:180]})
    return out


def offer(date, dry):
    b = briefing(date)
    items = offered(b)
    if dry:
        return print(json.dumps({"list": PICK_LIST, "alert_in_s": secs_until(PICK_AT), "items": items}, indent=1))
    osa(AS_RESET, PICK_LIST, "")
    osa(AS_ADD, PICK_LIST, PICK_PROMPT, f"Briefing {date}. Tick the topics, up to {MAX_PICKS}. "
        f"Nothing ticked by the wrap-up run: the first {MAX_PICKS}.", str(secs_until(PICK_AT)))
    for it in items:
        osa(AS_ADD, PICK_LIST, it["name"], "", "")
    out = BRIEFINGS / date
    out.mkdir(parents=True, exist_ok=True)
    (out / "wrapup.json").write_text(json.dumps({"offered": items, "offered_at": dt.datetime.now().isoformat(timespec="seconds")}, indent=1))
    print(f"offered {len(items)} topics in Reminders '{PICK_LIST}', alert at {PICK_AT[0]:02d}:{PICK_AT[1]:02d}")


def picks(date):
    w = json.loads((BRIEFINGS / date / "wrapup.json").read_text())
    try:
        done, how = set(osa(AS_DONE, PICK_LIST).splitlines()), "ticked"
    except (RuntimeError, subprocess.TimeoutExpired) as e:   # Reminders unreadable: the night still gets episodes
        done, how = set(), f"default (Reminders unreadable: {str(e)[-80:]})"
    chosen = [it for it in w["offered"] if it["name"] in done][:MAX_PICKS]
    if not chosen:
        chosen, how = w["offered"][:MAX_PICKS], how if how != "ticked" else "default (nothing ticked)"
    return [it["section"] for it in chosen], how


def safe_name(s):
    return re.sub(r"[^\w .,&()-]+", "", s).strip()[:90] or "episode"


def to_icloud(date, b, sections):
    """Copy the briefing mp3 and the picked episodes to iCloud Drive/Jarvis/Podcasts/<date>/; prune old days."""
    if not ICLOUD.parent.parent.is_dir():
        return None
    dest = ICLOUD / date
    dest.mkdir(parents=True, exist_ok=True)
    mp3, script = BRIEFINGS / f"{date}.mp3", BRIEFINGS / f"{date}.podcast.json"
    # the two-host script may name a pursuit (podcast-script.md), so the mp3 leaves only when its text is clean
    if mp3.is_file() and script.is_file() and clean(script.read_text()):
        shutil.copy2(mp3, dest / "00 Daily briefing.mp3")
    titles = {p["section"]: p["title"] for p in b.get("learn") or []}
    for n, sid in enumerate(sections, 1):
        m4a = BRIEFINGS / date / "learn" / f"{sid}.m4a"
        if m4a.is_file():
            shutil.copy2(m4a, dest / f"{n:02d} {safe_name(clean(titles.get(sid, '')) or f'Topic {n}')}.m4a")
    cutoff = (dt.date.fromisoformat(date) - dt.timedelta(days=KEEP_DAYS)).isoformat()
    try:
        n = int(osa(AS_PRUNE, str(ICLOUD), cutoff) or 0)
        if n:
            print(f"{n} podcast day{'s' if n != 1 else ''} before {cutoff} moved to the Trash")
    except (RuntimeError, subprocess.TimeoutExpired, ValueError) as e:   # old days stay; the copy still counts
        print(f"old podcast days not pruned ({str(e)[-120:]})")
    return dest


def counts(date):
    """Employer-side items as counts only: meeting preps, open mail, new roles, upgrades to decide or review."""
    out = []
    try:   # briefs the evening run (sync.py --evening) wrote for the next workday; the link names no client
        m = json.loads((REPO / "output" / "meetings" / "meetings.json").read_text())
        nxt = next_workday(date).isoformat()
        n = sum(x["start"][:10] == nxt and x["status"] == "ready" for x in m["meetings"])
        if n:
            out.append(f"{n} meeting prep{'s' if n != 1 else ''} ready for {nxt}: obsidian://open?vault=cbrain&file=MOCs%2FMeetings-Index")
    except (OSError, ValueError, KeyError):
        pass
    try:   # mail triaged in the last 7 days as answer/action with no decision yet (mail-triage decisions.json)
        mt = REPO / "output" / "mail-triage"   # same rule as `triage.py open`
        index = json.loads((mt / "index.json").read_text())
        decided = json.loads((mt / "decisions.json").read_text()) if (mt / "decisions.json").is_file() else {}
        since = (dt.datetime.now().timestamp() - 7 * 86400) * 1000
        open_mail = collections.Counter()
        for mid, e in index.items():
            f = mt / "triage" / f"{mid}.json"
            if f.is_file() and mid not in decided and not e.get("replied") and e.get("ms", 0) >= since:
                try:
                    open_mail[json.loads(f.read_text()).get("category")] += 1
                except ValueError:   # one corrupt file must not drop the whole line
                    pass
        if open_mail["answer"] or open_mail["action"]:
            out.append(f"Mail (7 days): {open_mail['answer']} to answer, {open_mail['action']} to act on")
    except (OSError, ValueError):
        pass
    try:
        sys.path.insert(0, str(REPO / "resources/skills/workflow-ops/role-scout/scripts"))
        import role_scout  # noqa: E402
        n = len(role_scout.open_roles())
        if n:
            out.append(f"{n} open role{'s' if n != 1 else ''} to look at (Reminders > Decisions)")
    except Exception:   # a count is a courtesy; never block the podcast list on it
        pass
    try:   # phone captures (phone-capture skill): answered or dictated in the last day, waiting, recordings failed
        caps = collections.Counter()
        since = dt.datetime.now() - dt.timedelta(days=1)
        for f in (REPO / "cbrain" / "notes" / "Captures").glob("*.md"):
            head = f.read_text(errors="ignore").split("\n---\n", 1)[0]
            status = re.search(r"^status: (\w+)", head, re.M)
            if status and (status.group(1) == "queued" or dt.datetime.fromtimestamp(f.stat().st_mtime) >= since):
                caps["dictated" if re.search(r"^route: dictation$", head, re.M) else status.group(1)] += 1
        if caps["done"] or caps["queued"] or caps["failed"] or caps["dictated"]:
            out.append(f"Phone captures: {caps['done']} answered, {caps['queued']} waiting, {caps['failed']} failed, "
                       f"{caps['dictated']} dictated (Obsidian: notes/Captures)")
        audio = REPO / "output" / "phone-capture" / "audio"
        is_audio = lambda f: f.is_file() and not f.name.startswith(".") and f.suffix.lower() in {".m4a", ".mp3", ".wav", ".aif", ".aiff", ".caf", ".aac"}   # Finder leaves .DS_Store
        stuck = [f for f in (audio / "Failed").glob("*") if is_audio(f)]
        if stuck:
            out.append(f"{len(stuck)} recording{'s' if len(stuck) != 1 else ''} not transcribed (Mac: output/phone-capture/audio/Failed)")
        old = dt.datetime.now().timestamp() - 2 * 3600   # out of iCloud, so gone from the phone, but not filed yet
        waiting = [f for d in (audio, audio / "English") for f in d.glob("*") if is_audio(f) and f.stat().st_mtime < old]
        if waiting:
            out.append(f"{len(waiting)} recording{'s' if len(waiting) != 1 else ''} waiting to be filed (Mac: output/phone-capture.log)")
    except OSError:
        pass
    waiting = collections.Counter()   # plan stage: Go or Defer on Reminders > Decisions; review stage: Apply or Discard in VS Code
    for st in (REPO / "output" / "tasks").glob("*/STATUS.json"):
        try:
            s = json.loads(st.read_text())
            if s.get("state") == "needs_input" and "runner: upgrade" in (st.parent / "TASK.md").read_text():
                waiting[s.get("stage")] += 1
        except (OSError, ValueError):
            pass
    if waiting["plan"]:
        out.append(f"{waiting['plan']} harness upgrade proposal{'s' if waiting['plan'] != 1 else ''} to decide (Reminders > Decisions)")
    if waiting["review"]:
        out.append(f"{waiting['review']} built upgrade{'s' if waiting['review'] != 1 else ''} to review (VS Code: check harness upgrades)")
    if dt.date.fromisoformat(date).weekday() == 6:   # Sunday evening, read Monday 07:00: jobs nobody used (usage_meter.py)
        try:
            import usage_meter
            line = usage_meter.unused_line(usage_meter.measure())
            if line:
                out.append(line)
        except Exception as e:   # a count is a courtesy; never block the podcast list on it, but leave a trace
            print(f"usage meter failed: {e!r}", file=sys.stderr)
    research = collections.Counter()   # idea research started from the phone (tasks.py dive): its pause or end
    for st in (REPO / "output" / "tasks").glob("*-deeper-*/STATUS.json"):
        s = load_json(st)
        if s.get("state") == "needs_input":
            research["waits for you (VS Code)"] += 1
        elif s.get("state") == "failed":
            research["failed"] += 1
        elif s.get("state") == "done" and dt.datetime.fromtimestamp(st.stat().st_mtime).date() >= dt.date.fromisoformat(date):
            research["done (output/research)"] += 1
    if research:
        out.append("Idea research: " + ", ".join(f"{n} {k}" for k, n in research.items()))
    work = collections.Counter(load_json(f).get("status") for f in (REPO / "output" / "work").glob("T*/task.json"))
    if work["questions"] or work["review"] or work["ready"]:   # work-queue skill; titles stay on the board
        out.append(f"Work queue: {work['questions']} waiting for your answers, {work['review']} to review, "
                   f"{work['ready']} queued (board: output/work/board.html)")
    return out


def load_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def morning(date, in_min, dry):
    b = briefing(date)
    w_file = BRIEFINGS / date / "wrapup.json"
    w = json.loads(w_file.read_text()) if w_file.is_file() else {}
    state_file = BRIEFINGS / date / "learn" / "state.json"
    state = json.loads(state_file.read_text()) if state_file.is_file() else {}
    sections = w.get("picked") or [s for s, st in state.items() if st.get("status") == "ready"]
    titles = {s["id"]: s["title"] for s in b["sections"]}
    learn = {p["section"]: p["title"] for p in b.get("learn") or []}
    ready = [s for s in sections if state.get(s, {}).get("status") == "ready"]
    lines = []
    for n, sid in enumerate(ready, 1):
        line = clean(f"{n}. {titles.get(sid, sid)}: {learn.get(sid, '')}") or f"{n}. (title held back by the outbound gate)"
        lines += [line, f"   https://notebooklm.google.com/notebook/{state[sid]['notebook']}"]
    extra = counts(date)
    if (BRIEFINGS / f"{date}.mp3").is_file() and not (ICLOUD / date / "00 Daily briefing.mp3").is_file():
        extra.append("Daily briefing audio stayed on the Mac (outbound gate)")
    body = "\n".join([*(["Audio: iCloud Drive > Jarvis > Podcasts > " + date] if (ICLOUD / date).is_dir() else []),
                      *lines, *(["", *extra] if extra else [])])
    name = f"Podcasts ready ({len(ready)})" if ready else "Briefing ready (no episodes)"
    delay = 60 * in_min if in_min is not None else secs_until(MORNING_AT, next_workday(date))
    if dry:
        return print(json.dumps({"list": MAIN_LIST, "name": name, "alert_in_s": delay, "body": body}, indent=1))
    for attempt in (1, 2):   # the reset runs first on every attempt, so a slow first add can't leave two reminders
        try:
            osa(AS_RESET, MAIN_LIST, "Podcasts ready")
            osa(AS_RESET, MAIN_LIST, "Briefing ready")
            delay = 60 * in_min if in_min is not None else secs_until(MORNING_AT, next_workday(date))
            osa(AS_ADD, MAIN_LIST, name, body, str(delay))
            break
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            if attempt == 2:
                raise
            print(f"Reminders did not answer ({str(e)[-120:]}); trying again", flush=True)
    print(f"morning reminder '{name}' set, alert in {delay // 60} min")


def latest(now=None):
    """Tonight's offer, or last night's when the run comes before noon (the Mac slept); never an older day."""
    now = now or dt.datetime.now()
    days = [now.date()] + ([now.date() - dt.timedelta(days=1)] if now.hour < 12 else [])
    for d in days:
        f = BRIEFINGS / d.isoformat() / "wrapup.json"
        if f.is_file() and "collected_at" not in json.loads(f.read_text()):
            return d.isoformat()
    return None


def collect(date, dry):
    if date == "latest":
        date = latest()
        if not date:
            return print("no offer from tonight (or last night) left to collect")
    sections, how = picks(date)
    print(f"picked ({how}): {', '.join(sections)}")
    if dry:
        return
    w_file = BRIEFINGS / date / "wrapup.json"
    w = json.loads(w_file.read_text())
    w.update(picked=sections, picked_how=how)
    w_file.write_text(json.dumps(w, indent=1))
    r = subprocess.run([sys.executable, str(SCRIPTS / "learn_podcasts.py"), date, "--sections", ",".join(sections), "--no-notify"])
    try:
        dest = to_icloud(date, briefing(date), sections)
        print(f"audio copied to {dest}" if dest else "iCloud Drive not found; audio stays on the Mac")
    except OSError as e:   # the reminder matters more than the copy
        print(f"iCloud copy failed ({e}); the reminder still goes out")
    morning(date, None, False)
    w.update(collected_at=dt.datetime.now().isoformat(timespec="seconds"))
    w_file.write_text(json.dumps(w, indent=1))
    return r.returncode


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ("offer", "collect", "morning") or not (
            re.fullmatch(r"\d{4}-\d{2}-\d{2}", a[1]) or (a[0] == "collect" and a[1] == "latest")):
        sys.exit(__doc__)
    dry = "--dry-run" in a
    if a[0] == "offer":
        offer(a[1], dry)
    elif a[0] == "collect":
        sys.exit(collect(a[1], dry) or 0)
    else:
        m = a[a.index("--in") + 1] if "--in" in a else None
        morning(a[1], int(m) if m else None, dry)
