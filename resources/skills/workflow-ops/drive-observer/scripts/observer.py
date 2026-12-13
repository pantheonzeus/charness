# /// script
# requires-python = ">=3.10"
# dependencies = ["google-api-python-client", "google-auth", "openpyxl"]
# ///
"""drive-observer: the deterministic half. launchd calls `tick` every 2 minutes.

  tick [--force] [--lookback N]
                      outside Mon-Fri 10:00-12:00 / 13:00-16:00 it exits at once (--force ignores the
                      window). Otherwise: find the Google Docs/Sheets/Slides you edited in the last hour (or since
                      just before the previous tick, max 24 h),
                      pick one whose text changed and that you paused on (or have edited for 15 min since
                      its last pass), export it to text and run the drive-observer agent on it.
                      --lookback N widens "the last hour" to N minutes, for a manual run.
  check <STATE_ROOT>  validate what one agent run wrote
  status              today's count, last runs, watched files

No LLM in this file. Drive access is read-only (the meeting-prep-loop token).
"""
import datetime as dt
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
REPO = SKILL.parents[3]
OUT = REPO / "output" / "drive-observer"
VAULT_DIR = REPO / "cbrain" / "notes" / "Drive-Observer"
STATE = OUT / "state.json"
LOCK = OUT / ".lock"
RUN_AGENT = REPO / "scripts" / "run_agent.sh"
TOKEN = Path.home() / ".config/meeting-prep-loop/drive-token.json"
SCOPE = "https://www.googleapis.com/auth/drive.readonly"

WINDOWS = ((dt.time(10), dt.time(12)), (dt.time(13), dt.time(16)))   # Mon-Fri, local time
LOOKBACK_MIN = 60      # own edits older than this are not "what you are working on"
QUIET_MIN = 3          # a pause this long after your last edit triggers a pass
REFRESH_MIN = 15       # while you keep editing, at most one pass per file this often
MAX_PER_DAY = 12       # analyses per day, all files together
MAX_CHARS = 120_000    # document text handed to the agent
TAB_HEAD, TAB_TAIL = 150, 50   # rows kept per long sheet tab

NATIVE = {
    "application/vnd.google-apps.document": "document",
    "application/vnd.google-apps.spreadsheet": "spreadsheet",
    "application/vnd.google-apps.presentation": "presentation",
}
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
HEADINGS = ("## What I see", "## What's missing", "## What's unclear", "## What you may not know you don't know")
CLI_ENV = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
REL = lambda p: str(Path(p).relative_to(REPO))
TOOLS = ["Read", "Glob", "Grep", "Write", "Bash(date:*)", "Bash(ls:*)",
         f"Bash(uv run {REL(__file__)} check:*)", f"Bash(uv run {__file__} check:*)"]
# The document is employer-internal: no web, no MCP connectors. The user's settings allow WebSearch
# globally, so the allow list above is not enough on its own.
NO_EGRESS = ["--strict-mcp-config", "--disallowedTools", "WebSearch", "WebFetch"]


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


def in_window(now):
    return now.weekday() < 5 and any(a <= now.time() < b for a, b in WINDOWS)


def alive():
    try:
        os.kill(int(LOCK.read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def drive():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    c = Credentials.from_authorized_user_file(str(TOKEN), [SCOPE])
    if not c.valid:
        if not (c.expired and c.refresh_token):
            raise RuntimeError(f"Google login at {TOKEN} is invalid: run meeting-prep-loop/scripts/drive_auth.py once")
        c.refresh(Request())
        tmp = TOKEN.with_suffix(".tmp")   # meeting-prep sync reads the same token: never leave it half-written
        tmp.write_text(c.to_json())
        os.chmod(tmp, 0o600)
        tmp.replace(TOKEN)
    return build("drive", "v3", credentials=c, cache_discovery=False)


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def recent(svc, cutoff):
    since = cutoff.strftime("%Y-%m-%dT%H:%M:%S")
    types = " or ".join(f"mimeType='{m}'" for m in NATIVE)
    res = svc.files().list(
        q=f"trashed=false and modifiedTime > '{since}' and ({types})", orderBy="modifiedByMeTime desc",
        corpora="allDrives", includeItemsFromAllDrives=True, supportsAllDrives=True, pageSize=20,
        fields="files(id,name,mimeType,modifiedByMeTime,parents,driveId,webViewLink)").execute()
    return [f for f in res.get("files", []) if f.get("modifiedByMeTime") and ts(f["modifiedByMeTime"]) > cutoff]


def folder_name(svc, f):
    parent = (f.get("parents") or [None])[0]
    if not parent:
        return "Shared with me"
    if parent == f.get("driveId"):
        return svc.drives().get(driveId=parent, fields="name").execute()["name"]
    return svc.files().get(fileId=parent, fields="name", supportsAllDrives=True).execute()["name"]


def safe(s):
    """A file name Obsidian and macOS both accept: no link or path characters, no leading dot."""
    s = re.sub(r'[\\/:*?"<>|#^\[\]]+', "-", s).strip(" .-")
    return re.sub(r"\s+", " ", s)[:120] or "untitled"


def flatten_sheet(data):
    import openpyxl
    values = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    formulas = openpyxl.load_workbook(io.BytesIO(data), data_only=False)
    parts = []
    for ws in values.worksheets:
        rows = [[("" if v is None else str(v)) for v in r] for r in ws.iter_rows(values_only=True)]
        rows = [" | ".join(r).rstrip(" |") for r in rows if any(x.strip() for x in r)]
        if len(rows) > TAB_HEAD + TAB_TAIL:
            rows = rows[:TAB_HEAD] + [f"... {len(rows) - TAB_HEAD - TAB_TAIL} rows omitted ..."] + rows[-TAB_TAIL:]
        sample = [f"{c.coordinate} {c.value[:200]}" for r in formulas[ws.title].iter_rows(min_row=1, max_row=3)
                  for c in r if isinstance(c.value, str) and c.value.startswith("=")][:25]
        parts.append(f"### TAB: {ws.title} ({ws.max_row} rows)\n" + "\n".join(rows)
                     + ("\n#### Formulas (rows 1-3)\n" + "\n".join(sample) if sample else ""))
    return "\n\n".join(parts)


def export_text(svc, f):
    kind = NATIVE[f["mimeType"]]
    if kind == "spreadsheet":
        text = flatten_sheet(svc.files().export(fileId=f["id"], mimeType=XLSX).execute())
    else:
        text = svc.files().export(fileId=f["id"], mimeType="text/plain").execute().decode("utf-8", "replace")
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + f"\n\n[... cut at {MAX_CHARS} characters ...]"
    return text


def cutoff(state, now_utc, lookback):
    """The last `lookback` minutes, stretched back to just before the previous tick (max 24 h), so a file
    you were still editing when a window closed is picked up when the next one opens."""
    since = now_utc - dt.timedelta(minutes=lookback)
    if state.get("last_tick"):
        since = min(since, max(ts(state["last_tick"]) - dt.timedelta(minutes=5), now_utc - dt.timedelta(hours=24)))
    return since


def due(f, st, now_utc):
    """A file is due when you edited it since its last pass, and paused on it or kept at it for REFRESH_MIN."""
    mine = ts(f["modifiedByMeTime"])
    if st and st.get("seen") and mine <= ts(st["seen"]):
        return False
    quiet = now_utc - mine >= dt.timedelta(minutes=QUIET_MIN)
    stale = bool(st) and now_utc - ts(st["analyzed"]) >= dt.timedelta(minutes=REFRESH_MIN)
    return quiet or stale


def tick(force, lookback=LOOKBACK_MIN):
    now = dt.datetime.now()
    if not force and not in_window(now):
        return
    if alive():
        return log("previous run still alive; skipping")
    OUT.mkdir(parents=True, exist_ok=True)
    LOCK.write_text(str(os.getpid()))
    try:
        state = load(STATE, {"day": "", "count": 0, "files": {}, "runs": []})
        if state["day"] != now.strftime("%F"):
            state.update(day=now.strftime("%F"), count=0)
        if state["count"] >= MAX_PER_DAY:
            return log(f"daily cap of {MAX_PER_DAY} reached; no run")
        now_utc = dt.datetime.now(dt.timezone.utc)
        try:
            svc = drive()
            files = recent(svc, cutoff(state, now_utc, lookback))
            state["last_tick"] = now_utc.isoformat()
        except Exception as e:  # expired login or network: report and try again next tick
            return log(f"drive: {type(e).__name__}: {e}")
        for f in files:
            st = state["files"].get(f["id"])
            if not due(f, st, now_utc):
                continue
            try:
                text = export_text(svc, f)
            except Exception as e:  # too large to export, or access changed: skip this file this tick
                log(f"export {f['name']}: {type(e).__name__}: {e}")
                continue
            digest = hashlib.sha256(text.encode()).hexdigest()
            if st and st.get("hash") == digest:
                st["seen"] = f["modifiedByMeTime"]
                continue
            try:
                folder = folder_name(svc, f)
            except Exception as e:  # parent unreadable or Drive hiccup: still observe, under a fixed name
                log(f"folder of {f['name']}: {type(e).__name__}: {e}")
                folder = "Unknown folder"
            run_one(f, folder, text, digest, state, now)
            break   # one pass per tick; the next tick takes the next file
        save(STATE, state)
    finally:
        LOCK.unlink(missing_ok=True)


def run_one(f, folder, text, digest, state, now):
    stamp = now.strftime("%Y%m%d-%H%M%S")
    root = REPO / "output" / ".runs" / f"{stamp}-drive-observer"
    root.mkdir(parents=True)
    base = f"{safe(folder)} - {safe(f['name'])}"
    report, note = OUT / f"{base}.md", VAULT_DIR / f"{base}.md"
    (root / "doc.txt").write_text(text)
    previous = None
    if report.exists():
        previous = root / "PREVIOUS.md"
        previous.write_text(report.read_text())
    save(root / "TASK.json", {
        "run": stamp, "file": {"name": f["name"], "kind": NATIVE[f["mimeType"]], "folder": folder,
                               "link": f.get("webViewLink", ""), "modified_by_me": f["modifiedByMeTime"]},
        "doc_text": REL(root / "doc.txt"), "previous_report": REL(previous) if previous else None,
        "output_md": REL(report), "vault_md": REL(note)})
    (root / "RESPONSE.md").write_text(
        f"# drive-observer {stamp}: {base}\n- [ ] read doc.txt (and PREVIOUS.md if any)\n"
        "- [ ] picked the lens skill(s) and read their SKILL.md\n- [ ] checked the vault for context\n"
        "- [ ] wrote output_md and vault_md\n- [ ] observer.py check prints OK\n")
    prompt = (f"Read and follow resources/skills/workflow-ops/drive-observer/SKILL.md (a repo skill: open it with Read, "
              f"not the Skill tool) for the task packet {REL(root)}/TASK.json. Your STATE_ROOT is {REL(root)}/. "
              f"Finish with `uv run {REL(__file__)} check {REL(root)}` printing OK.")
    log(f"pass on {base}")
    state["count"] += 1
    state["files"][f["id"]] = {"name": base, "hash": digest, "seen": f["modifiedByMeTime"],
                               "analyzed": dt.datetime.now(dt.timezone.utc).isoformat()}
    save(STATE, state)
    subprocess.run(["bash", str(RUN_AGENT), "drive-observer", str(root / "RESPONSE.md"), prompt,
                    "--permission-mode", "acceptEdits", *NO_EGRESS, "--allowedTools", *TOOLS],
                   cwd=REPO, env=CLI_ENV, stdin=subprocess.DEVNULL)
    errs = check(root, (report, note), f.get("webViewLink", ""))
    log(f"check {'OK' if not errs else 'FAILED: ' + '; '.join(errs[:3])}")
    state["runs"] = (state["runs"] + [{"at": stamp, "file": base, "ok": not errs, "errors": errs[:3]}])[-300:]
    if not errs:
        notify("Drive observer", f"{f['name']}: new observations")


def notify(title, message):
    subprocess.run(["osascript", "-e", f"display notification {json.dumps(message)} with title {json.dumps(title)}"],
                   capture_output=True)


def check(root, paths=None, link=None):
    """paths/link: what run_one computed. Without them (the agent's own check) they come from TASK.json."""
    root = Path(root)
    task = load(root / "TASK.json", None)
    try:
        paths = paths or (REPO / task["output_md"], REPO / task["vault_md"])
        link = task["file"]["link"] if link is None else link
        since = (root / "TASK.json").stat().st_mtime
    except (TypeError, KeyError, OSError):
        return ["TASK.json missing or malformed"]
    errs = []
    for p in paths:
        if not p.exists() or p.stat().st_mtime < since:
            errs.append(f"not written this run: {REL(p)}")
            continue
        body = p.read_text()
        errs += [f"{REL(p)}: missing '{h}'" for h in HEADINGS if h not in body]
        if link and link not in body:
            errs.append(f"{REL(p)}: no link to the Drive file")
    vault = paths[1]
    if vault.exists() and not re.search(r"^provenance:\s*derived-untrusted\b", vault.read_text()[:1500], re.M):
        errs.append(f"{REL(vault)}: provenance is not derived-untrusted")
    spine = (root / "RESPONSE.md").read_text() if (root / "RESPONSE.md").exists() else ""
    if "- [ ]" in spine.replace("- [ ] observer.py check prints OK", ""):
        errs.append("RESPONSE.md has open boxes")
    return errs


def status():
    state = load(STATE, {})
    print(json.dumps({"window": "Mon-Fri 10:00-12:00, 13:00-16:00", "in_window_now": in_window(dt.datetime.now()),
                      "day": state.get("day"), "count": state.get("count", 0), "cap": MAX_PER_DAY,
                      "last_runs": state.get("runs", [])[-5:]}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "tick":
        try:
            lookback = int(sys.argv[sys.argv.index("--lookback") + 1]) if "--lookback" in sys.argv else LOOKBACK_MIN
        except (IndexError, ValueError):
            sys.exit("--lookback needs a number of minutes")
        tick("--force" in sys.argv, lookback)
    elif cmd == "check" and len(sys.argv) > 2:
        errs = check(sys.argv[2])
        print("OK" if not errs else "\n".join(errs))
        sys.exit(1 if errs else 0)
    elif cmd == "status":
        status()
    else:
        sys.exit(__doc__)
