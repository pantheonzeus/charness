#!/usr/bin/env python3
"""Play the breakfast podcasts on this Mac from the phone: text yourself, the Mac plays and answers in the thread.

  "play 2" (or just "2")     the second episode in the 07:00 reminder "Podcasts ready", same numbers
  "play briefing" (or "0")   the daily briefing mp3
  "play robots"              the episode whose title shares the most words with the request
  "stop" / "pause"           stops what's playing

  phone_play.py drain           act on the texts the watcher queued (launchd com.cbrain.phone-play-handle)
  phone_play.py handle <text>   one text, by hand; anything that isn't a command is ignored
  phone_play.py build           compile the watcher (scripts/phone_play_watch.swift) to output/phone-play/bin/
  phone_play.py selftest        the commands against a fake briefing; plays nothing, sends nothing

Who reads Messages: only the compiled watcher, run by launchd (com.cbrain.phone-play), with Full Disk Access granted
to that one binary. A child process would inherit that access, so the watcher starts none: it reads only iMessages in
your 1:1 thread with yourself (~/.config/cbrain/imessage-to), skips texts older than 5 minutes (the Mac was asleep)
and writes command-shaped ones to ~/Library/Application Support/cbrain/phone-play/spool/. launchd starts `drain` (its own job, no Full Disk
Access) when that folder changes. Texts starting with "Ask:" go to the phone-ask skill's own spool instead, voice messages
and work-queue texts ("Todo:", "T12: ...") to the work-queue skill's. No model, no agent: a fixed command list, and afplay only plays files from
output/briefings. The answer in the thread carries an episode title only when outbound_gate passes it
(public research, the same titles the 07:00 reminder shows); otherwise just the number.
"""
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BRIEFINGS = REPO / "output" / "briefings"
OUT = REPO / "output" / "phone-play"
PID, PLAYS = OUT / "player.pid", OUT / "plays.jsonl"   # plays.jsonl: a use signal for scripts/usage_meter.py
SPOOL = Path.home() / "Library" / "Application Support" / "cbrain" / "phone-play" / "spool"   # outside the repo agents write to
MAX_AGE_S = 300
HANDLE_F = Path.home() / ".config" / "cbrain" / "imessage-to"
SOURCE = Path(__file__).resolve().parent / "phone_play_watch.swift"
EXE = OUT / "bin" / "phone-play-watch"
sys.path.insert(0, str(REPO / "scripts"))
import outbound_gate  # noqa: E402

AS_SEND = """on run argv
tell application "Messages" to send (item 1 of argv) to participant (item 2 of argv) of (1st account whose service type = iMessage)
end run"""


def episodes(briefings=BRIEFINGS):
    """(date, [(title, m4a)]) for the newest collected night, numbered as the 07:00 reminder."""
    for w_file in sorted(briefings.glob("????-??-??/wrapup.json"), reverse=True):
        w, day = json.loads(w_file.read_text()), w_file.parent
        if not w.get("picked"):
            continue
        state_f = day / "learn" / "state.json"
        state = json.loads(state_f.read_text()) if state_f.is_file() else {}
        b_file = briefings / f"{day.name}.json"
        b = json.loads(b_file.read_text()) if b_file.is_file() else {}
        titles = {p["section"]: p["title"] for p in b.get("learn") or []}
        eps = [(titles.get(s, s), day / "learn" / f"{s}.m4a") for s in w["picked"]
               if re.fullmatch(r"[a-z0-9-]+", s) and state.get(s, {}).get("status") == "ready"
               and (day / "learn" / f"{s}.m4a").is_file()]
        return day.name, eps
    return "", []


def latest_mp3(briefings=BRIEFINGS):
    """The newest daily briefing, whether or not that night had episodes picked."""
    return max((f for f in briefings.glob("????-??-??.mp3") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", f.stem, re.A)),
               default=None)


def words(s):
    return {w for w in re.findall(r"[a-z0-9äöüß]+", s.lower()) if len(w) > 3}


def parse(text):
    """("stop", None) | ("play", "2" / "briefing" / words) | None for anything else."""
    t = text.strip().lower().rstrip(".!")
    if re.fullmatch(r"(stop|pause|stopp)( it| the podcast)?", t):
        return "stop", None
    m = re.fullmatch(r"(?:play|listen to|spiel|spiele)\s+(?:#|no\.?|number|nr\.?)?\s*(.+)", t) or re.fullmatch(r"([0-9])", t)
    if not m:
        return None
    want = m.group(1).strip()
    return "play", "briefing" if want in ("0", "briefing", "the briefing", "daily briefing") else want


def pick(want, mp3, eps):
    """(label, file) or None."""
    if want == "briefing":
        return ("the daily briefing", mp3) if mp3 else None
    if re.fullmatch(r"[0-9]+", want):
        n = int(want)
        return (f"{n}. {eps[n - 1][0]}", eps[n - 1][1]) if 1 <= n <= len(eps) else None
    score, n = max(((len(words(want) & words(t)), i) for i, (t, _) in enumerate(eps)), default=(0, 0))
    return (f"{n + 1}. {eps[n][0]}", eps[n][1]) if score else None


def stop():
    """Kill the afplay this script started; a stale pid that is no longer afplay is left alone."""
    try:
        pid = int(PID.read_text())
        comm = subprocess.run(["ps", "-p", str(pid), "-o", "comm="], capture_output=True, text=True).stdout.strip()
        if comm.endswith("afplay"):
            os.kill(pid, signal.SIGTERM)
            return True
    except (OSError, ValueError):
        pass
    finally:
        PID.unlink(missing_ok=True)
    return False


def play(f):
    stop()
    OUT.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen(["afplay", str(f)], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    PID.write_text(str(p.pid))


def send(msg):
    try:
        to = HANDLE_F.read_text().strip()
        if to:
            subprocess.run(["osascript", "-e", AS_SEND, msg, to], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"answer not sent: {e}", flush=True)


def handle(text, player=play, stopper=stop, say=send, briefings=BRIEFINGS, plays=PLAYS):
    """Returns what it did, for the log. The text itself is never logged."""
    cmd = parse(text)
    if not cmd:
        return "ignored a text that is no command"
    if cmd[0] == "stop":
        say("Jarvis: stopped." if stopper() else "Jarvis: nothing was playing.")
        return "stop"
    day, eps = episodes(briefings)
    mp3 = latest_mp3(briefings)
    hit = pick(cmd[1], mp3, eps)
    if not hit:
        say(f"Jarvis: no match. Text play 1 to {len(eps)}, or play briefing." if eps or mp3
            else "Jarvis: no podcasts on the Mac yet.")
        return "no match"
    player(hit[1])
    try:   # the play log feeds usage_meter.py; the answer to the phone matters more
        plays.parent.mkdir(parents=True, exist_ok=True)
        with plays.open("a") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "file": hit[1].name}) + "\n")
    except OSError as e:
        print(f"play not logged: {e}", flush=True)
    label = hit[0] if not outbound_gate.scan(hit[0], public=True) else hit[0].split(".")[0]
    day = hit[1].stem if hit[1] == mp3 else day
    say(f"Jarvis: playing {label} ({day}). Text stop to end it.")
    return f"playing {hit[1].name} ({day})"


def drain(spool=SPOOL, act=handle):
    """The queued texts in rowid order; each file is gone before it acts, so a crash never replays a command."""
    for f in sorted(spool.glob("*.cmd"), key=lambda f: int(f.stem) if f.stem.isdigit() else 0):
        try:
            text, age = f.read_text(errors="ignore")[:200], time.time() - f.stat().st_mtime
            f.unlink()
        except OSError:
            continue
        print(act(text) if age <= MAX_AGE_S else "skipped a queued text older than 5 minutes", flush=True)


def build():
    EXE.parent.mkdir(parents=True, exist_ok=True)
    tmp = EXE.parent / "build.tmp"
    r = subprocess.run(["/usr/bin/xcrun", "swiftc", "-O", "-parse-as-library", "-o", str(tmp), str(SOURCE)],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"build failed: {r.stderr.strip()[-600:]}")
    tmp.replace(EXE)
    print(f"built {EXE}\nGrant it Full Disk Access once (again after every rebuild): System Settings > Privacy & "
          f"Security > Full Disk Access > + > Cmd-Shift-G > {EXE}")


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        for day, picked in (("2026-12-12", ["a"]), ("2026-12-13", ["robots", "legacy", "gone", "late", "../x"])):
            (root / day / "learn").mkdir(parents=True)
            (root / day / "x.m4a").write_bytes(b"x")   # what a section id "../x" would point at
            (root / day / "wrapup.json").write_text(json.dumps({"picked": picked}))
            (root / f"{day}.json").write_text(json.dumps({"learn": [
                {"section": "robots", "title": "World models for robots"},
                {"section": "legacy", "title": "AI for legacy software"},
                {"section": "late", "title": "Still generating"}]}))
            state = {s: {"status": "ready"} for s in picked if s != "late"}
            (root / day / "learn" / "state.json").write_text(json.dumps(state))
            for s in picked:
                if s not in ("gone", "../x"):
                    (root / day / "learn" / f"{s}.m4a").write_bytes(b"x")
        (root / "2026-12-13.mp3").write_bytes(b"x")
        (root / "2026-12-14").mkdir()
        (root / "2026-12-14" / "wrapup.json").write_text(json.dumps({"offered": []}))   # offered, not yet collected
        (root / "2026-12-14.mp3").write_bytes(b"x")   # a Friday briefing: no episodes, still the newest briefing
        played, said = [], []

        def run(text):
            return handle(text, player=played.append, stopper=lambda: True, say=said.append, briefings=root,
                          plays=root / "plays.jsonl")

        day, eps = episodes(root)
        assert day == "2026-12-13" and [t for t, _ in eps] == ["World models for robots", "AI for legacy software"], eps
        assert run("Play 2.") == "playing legacy.m4a (2026-12-13)" and "2. AI for legacy software" in said[-1]
        assert run("1") == "playing robots.m4a (2026-12-13)"
        assert run("play briefing") == run("0") == "playing 2026-12-14.mp3 (2026-12-14)" and "(2026-12-14)" in said[-1]
        assert run("spiel robots") == "playing robots.m4a (2026-12-13)"
        assert run("play 3") == "no match" and "play 1 to 2" in said[-1]   # not ready, no file: not numbered
        assert run("play quantum") == run("play ²") == "no match"
        n = len(played)
        for t in ("hello", "12", "play", "call me at 3", "stop the car", "Jarvis: playing 2", "²"):
            assert run(t) == "ignored a text that is no command", t
        assert len(played) == n
        assert run("Stop") == "stop" and said[-1] == "Jarvis: stopped."
        real_scan = outbound_gate.scan
        outbound_gate.scan = lambda text, public: ["flagged"]   # a title the gate holds back leaves only its number
        try:
            assert run("play 2") == "playing legacy.m4a (2026-12-13)" and said[-1] == "Jarvis: playing 2 (2026-12-13). Text stop to end it."
        finally:
            outbound_gate.scan = real_scan
        spool = root / "spool"
        spool.mkdir()
        for name, text in (("10.cmd", "play 1"), ("9.cmd", "stop"), (".11.tmp", "play 2"), ("12.cmd", "play 2")):
            (spool / name).write_text(text)
        os.utime(spool / "12.cmd", (time.time() - 600, time.time() - 600))
        acted = []

        def act(t):   # each file is gone before its command acts: a crash mid-command never replays it
            assert not any(f.suffix == ".cmd" and f.read_text() == t for f in spool.iterdir()), t
            acted.append(t)
            return t
        drain(spool, act)
        assert acted == ["stop", "play 1"] and sorted(f.name for f in spool.iterdir()) == [".11.tmp"], (acted, list(spool.iterdir()))
        empty = root / "none"
        empty.mkdir()
        assert len((root / "plays.jsonl").read_text().splitlines()) == len(played), "every play is logged for the usage meter"
        assert handle("play 1", played.append, lambda: False, said.append, empty, root / "plays.jsonl") == "no match"
        assert said[-1] == "Jarvis: no podcasts on the Mac yet."
    print("selftest OK")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["drain"]:
        drain()
    elif a[:1] == ["handle"] and len(a) == 2:
        print(handle(a[1]), flush=True)
    elif a == ["build"]:
        build()
    elif a == ["selftest"]:
        selftest()
    else:
        sys.exit(__doc__)
