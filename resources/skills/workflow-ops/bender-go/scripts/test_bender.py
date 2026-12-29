import datetime as dt
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location("bender", sys.argv[1])
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

sp = b.split_prompt
cases = {
    "\ufeffWrite a memo on X.\r\n\r\nBender go!\r\n\r\n": True,   # Docs export: BOM, CRLF, trailing blanks
    "Write a memo.\n  bender   GO! \n": True,
    "Write a memo.\nBender go\n": False,
    "Bender go!\nWrite a memo.\n": False,
    "Write a memo. Bender go!\n": False,
    "Bender go!\n": False,
    "Notes about Bender. Let's go!\n": False,
    "Write a memo.\nBender go!!\n": False,
}
bad = [t for t, want in cases.items() if bool(sp(t)) != want]
assert not bad, bad
assert sp("A\nBender go!")[0] == "A"
assert sp("A  b\nBender go!")[1] == sp("A b\n\nBender go!\n")[1]
assert sp("A\nBender go!")[1] != sp("B\nBender go!")[1]
assert b.strip_trigger("x\n Bender GO! \ny") == "x\ny"

ok = {"mimeType": b.DOC, "ownedByMe": True, "shared": False, "lastModifyingUser": {"me": True}, "parents": ["F"],
      "name": "memo"}
assert b.gate(ok, {"F"}) == []
assert b.gate({**ok, "parents": ["S"]}, {"F", "S"}) == [], "a doc in a subfolder of the tree qualifies"
for k, v in [("ownedByMe", False), ("shared", True), ("lastModifyingUser", {"me": False}), ("parents", ["G"]),
             ("parents", ["F", "G"]), ("appProperties", {"bender": "result"}), ("name", "memo — Bender result x"),
             ("mimeType", "application/vnd.google-apps.spreadsheet")]:
    assert b.gate({**ok, k: v}, {"F"}), (k, v)


class Call:
    def __init__(self, v): self.v = v
    def execute(self):
        if isinstance(self.v, Exception): raise self.v
        return self.v


import re as _re


MINE = {"ownedByMe": True, "shared": False, "trashed": False}
TREE = {"ROOT": {**MINE, "parents": []}, "F": {**MINE, "parents": ["ROOT"]}}


class FakeDrive:
    """folders: {id: metadata with parents}; F is the Bender folder below My Drive's ROOT. `folder` overrides F.
    The doc list is the 'me in owners' search across the whole Drive, in two pages."""
    def __init__(self, docs, texts, folder=None, foreign=0, folders=None):
        self.docs, self.texts, self.foreign = docs, texts, foreign
        self.folders = {**TREE, **(folders or {})}
        if folder:
            self.folders["F"] = {**self.folders["F"], **folder}
        self.gets = 0
    def files(self): return self
    def revisions(self): return Rev(self.foreign)
    def get(self, fileId, **k):
        self.gets += 1
        return Call(self.folders[fileId])
    def list(self, q="", pageToken=None, **k):
        assert "'me' in owners" in q and b.FOLDER not in q, q
        half = len(self.docs) // 2
        if pageToken is None and half:
            return Call({"files": self.docs[:half], "nextPageToken": "p2"})
        return Call({"files": self.docs[half:] if pageToken else self.docs})
    def export(self, fileId, **k): return Call(self.texts[fileId])


class Rev:
    def __init__(self, n): self.n = n
    def list(self, **k): return Call({"revisions": [{"lastModifyingUser": {"me": True}}] + [{"lastModifyingUser": {"me": False}}] * self.n})


assert (b.REPO / "scripts" / "run_agent.sh").is_file() and b.RUNNER.is_file(), f"REPO resolves to the repo root: {b.REPO}"
tmp = Path(tempfile.mkdtemp())
b.OUT, b.STATE, b.LOCK, b.CONFIG, b.WORK = tmp, tmp / "state.json", tmp / ".lock", tmp / "config.json", tmp / "w"
b.notify = lambda *a: None
b.CONFIG.write_text(json.dumps({"folder_id": "F"}))
old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=5)).isoformat()
doc = {**ok, "id": "d1", "modifiedByMeTime": old}
text = {"d1": b"Write a memo.\nBender go!\n"}
fired = []
runner = lambda f, p, folder: fired.append((f["id"], p, folder)) or "root"
state = lambda: json.loads(b.STATE.read_text())

b.tick(False, 60, FakeDrive([doc], text), runner)
assert fired == [("d1", "Write a memo.", "F")], fired
b.tick(False, 60, FakeDrive([doc], text), runner)
assert len(fired) == 1, "same prompt must not fire twice"
b.tick(False, 60, FakeDrive([doc], {"d1": b"Write a longer memo.\nBender go!\n"}), runner)
assert len(fired) == 1, "editing the prompt with the trigger left in place must not re-fire"
b.tick(False, 60, FakeDrive([doc], {"d1": b"Write a longer memo.\n"}), runner)
assert len(fired) == 1 and state()["files"]["d1"]["armed"], "trigger gone: re-armed, nothing fired"
b.tick(False, 60, FakeDrive([doc], {"d1": b"Write a longer memo.\nBender go!\n"}), runner)
assert len(fired) == 2 and fired[-1][1] == "Write a longer memo.", "re-typed trigger fires once more"
b.tick(False, 60, FakeDrive([doc], {"d1": b"Write a longer memo.\nBender go!\n"}), runner)
assert len(fired) == 2, "and only once"

def crash(*a): raise RuntimeError("boom")
b.tick(False, 60, FakeDrive([doc], {"d1": b"Crash prompt.\nBender go!\n"}), crash)
n = state()["count"]
b.tick(False, 60, FakeDrive([doc], {"d1": b"Crash prompt.\nBender go!\n"}), runner)
assert len(fired) == 2 and state()["count"] == n, "a crashed run must not re-fire"

fresh = {**doc, "id": "d2", "modifiedByMeTime": dt.datetime.now(dt.timezone.utc).isoformat()}
b.tick(False, 60, FakeDrive([fresh], {"d2": b"Quiet.\nBender go!\n"}), runner)
assert len(fired) == 2, "quiet window"
b.tick(False, 60, FakeDrive([{**doc, "id": "d3"}], {"d3": b"Foreign.\nBender go!\n"}, foreign=1), runner)
assert len(fired) == 2, "foreign revision blocks"
b.tick(False, 60, FakeDrive([{**doc, "id": "d4"}], {"d4": b"Shared folder.\nBender go!\n"},
                            folder={"shared": True, "ownedByMe": True}), runner)
assert len(fired) == 2, "shared folder blocks everything"
b.tick(True, 60, FakeDrive([{**doc, "id": "d5"}], {"d5": b"Dry.\nBender go!\n"}), runner)
assert len(fired) == 2 and "d5" not in state()["files"], "dry run fires nothing"

s = state(); s["count"] = b.MAX_PER_DAY; b.STATE.write_text(json.dumps(s))
b.tick(False, 60, FakeDrive([{**doc, "id": "d6"}], {"d6": b"Capped.\nBender go!\n"}), runner)
assert len(fired) == 2, "daily cap"
s = state(); s["day"] = "2000-01-01"; b.STATE.write_text(json.dumps(s))
b.tick(False, 60, FakeDrive([{**doc, "id": "d6"}], {"d6": b"Capped.\nBender go!\n"}), runner)
assert len(fired) == 3, "cap resets on a new day"

b.tick(False, 60, FakeDrive([{**doc, "id": "d7"}, {**doc, "id": "d8"}],
                            {"d7": b"One.\nBender go!\n", "d8": b"Two.\nBender go!\n"}), runner)
assert len(fired) == 4, "one run per tick"

b.tick(False, 60, FakeDrive([{**doc, "id": "d9"}], {"d9": b"Nine.\nBender go!\n"}), runner)
n9 = len(fired)
b.tick(False, 60, FakeDrive([{**doc, "id": "d9"}], {"d9": b"Nine.\nBender go!\nmore text\n"}), runner)
assert not state()["files"]["d9"]["armed"], "trigger pushed off the last line must not re-arm"
b.tick(False, 60, FakeDrive([{**doc, "id": "d9"}], {"d9": b"Nine.\nBender go!\n"}), runner)
assert len(fired) == n9, "so deleting the extra text does not re-fire"

for s_ in ["ghp_" + "a" * 36, "AKIA" + "B" * 16, "sk-" + "x" * 40, "xoxb-123-abc", "github_pat_11AB", "API_KEY=" + "abcdef123456789"]:
    assert b.SECRET_RE.search(s_), s_
assert not b.SECRET_RE.search("A normal checklist about tokens of appreciation and keys to success.")

import os, subprocess, time as _t
fake = tmp / "bin"; fake.mkdir()
(fake / "claude").write_text("#!/bin/sh\nsleep 3177\n"); (fake / "claude").chmod(0o755)
b.RUNNER = fake / "claude"   # stands in for run_agent.sh: what matters is that the whole group dies
b.RUN_TIMEOUT_S, b.REPO = 2, tmp
(tmp / "output" / ".runs").mkdir(parents=True)
b.run({"id": "t", "name": "timeout", "parents": ["F"]}, "p", "F")
_t.sleep(0.5)
left = subprocess.run(["pgrep", "-f", "sleep 3177"], capture_output=True, text=True).stdout.strip()
assert not left, f"timed-out claude still running: {left}"
deep = {f"D{i}": {**MINE, "parents": [f"D{i - 1}" if i else "F"]} for i in range(12)}   # 12 levels below F
folders = {**deep, "X": {**MINE, "shared": True, "parents": ["F"]}, "X2": {**MINE, "parents": ["X"]},
           "O": {**MINE, "parents": ["ROOT"]}, "T": {**MINE, "trashed": True, "parents": ["F"]},
           "M": {**MINE, "parents": ["F", "O"]}, "N": {**MINE, "ownedByMe": False, "parents": ["F"]},
           "L1": {**MINE, "parents": ["L2"]}, "L2": {**MINE, "parents": ["L1"]}}
fd = FakeDrive([], {}, folders=folders)
assert b.under_root(fd, "D11", "F", {}), "twelve levels down is below the Bender folder"
for fid in ["X2", "X", "O", "T", "M", "N", "L1", "ROOT"]:
    assert not b.under_root(fd, fid, "F", {}), fid
assert not b.under_root(FakeDrive([], {}, folder={"shared": True}, folders=folders), "D3", "F", {}), "shared root"
cache, fd.gets = {}, 0
b.under_root(fd, "D11", "F", cache); n_first = fd.gets
b.under_root(fd, "D10", "F", cache)
assert fd.gets == n_first and cache["D5"] is True, "one tick walks each folder once"
nf = len(fired)
b.tick(False, 60, FakeDrive([{**doc, "id": "s1", "parents": ["D11"]}], {"s1": b"Sub.\nBender go!\n"}, folders=folders), runner)
assert len(fired) == nf + 1 and fired[-1][2] == "D11", "a doc twelve levels down fires, result goes to its own folder"
b.tick(False, 60, FakeDrive([{**doc, "id": "x1", "parents": ["X2"]}], {"x1": b"Under.\nBender go!\n"}, folders=folders), runner)
b.tick(False, 60, FakeDrive([{**doc, "id": "o1", "parents": ["O"]}], {"o1": b"Outside.\nBender go!\n"}, folders=folders), runner)
assert len(fired) == nf + 1, "a doc under a shared folder or outside the Bender folder never fires"
two = [{**doc, "id": "p1", "parents": ["O"]}, {**doc, "id": "p2", "parents": ["D0"]}]
got, ok_folders = b.candidates(FakeDrive(two, {}, folders=folders), "F", dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc))
assert [f["id"] for f in got] == ["p2"] and "D0" in ok_folders and "O" not in ok_folders, "both pages read, outside dropped"

import os as _os, zipfile as _zip
dl = tmp / "work" / "deliver"; dl.mkdir(parents=True)
(dl / "deck.pptx").write_bytes(b"PK-not-a-zip"); (dl / "sub").mkdir(); (dl / "sub" / "data.csv").write_text("a,b\n1,2\n")
got = b.collect(dl, tmp / "dest1")
assert isinstance(got, list) and sorted(x.name for x in got) == ["deck.pptx", "sub-data.csv"], got
assert b.collect(tmp / "work" / "none", tmp / "dest0") == [], "no deliver folder = no assets"
_os.symlink(_os.path.expanduser("~/.config/bender/config.json"), dl / "leak.txt")
assert isinstance(b.collect(dl, tmp / "dest2"), str), "symlink refused"
(dl / "leak.txt").unlink()
_os.link(dl / "sub" / "data.csv", tmp / "hard.csv")
assert isinstance(b.collect(dl, tmp / "dest3"), str), "hard link refused"
(tmp / "hard.csv").unlink()
with _zip.ZipFile(dl / "deck.pptx", "w") as z:
    z.writestr("ppt/slides/slide1.xml", "<a:t>key ghp_" + "a" * 36 + "</a:t>")
assert isinstance(b.collect(dl, tmp / "dest4"), str), "credential inside a pptx refused"
(dl / "deck.pptx").unlink()
for i in range(b.MAX_ASSETS + 1):
    (dl / f"f{i}.txt").write_text("x")
assert isinstance(b.collect(dl, tmp / "dest5"), str), "too many files refused"

sb = b.sandbox(Path("/W"))["sandbox"]
assert sb["network"]["allowedDomains"] == [], "no network"
assert sb["filesystem"]["allowWrite"] == ["/W"], "only the work folder is writable"
assert str(b.REPO) in sb["filesystem"]["denyWrite"] and str(Path.home() / ".cache") in sb["filesystem"]["denyWrite"]
dr = set(sb["filesystem"]["denyRead"])
home = Path.home()
for must in [home / ".config", home / ".ssh", home / ".claude", home / "Library", home / "Documents"]:
    assert not must.exists() or str(must) in dr, must
for keep in [home / "GitHub" / next(iter(b.KEEP["GitHub"])), home / "Bender", home / ".local/share/uv", home / ".local/bin"]:
    assert str(keep) not in dr, keep
others = [p for p in (home / "GitHub").iterdir() if p.name not in b.KEEP["GitHub"]]
assert all(str(p) in dr for p in others), "other repos and files in ~/GitHub are unreadable"
assert all(f"Read(/{p}/**)" in b.no_read() for p in others[:3])
env = b.run_env(Path("/W"))
assert not any(k for k in env if "KEY" in k or "TOKEN" in k or "SECRET" in k), "no keys in the run's environment"
assert env["TMPDIR"] == "/W/tmp" and env["UV_OFFLINE"] == "1"

assert "credential" in b.secret_in(b"x AKIA" + b"B" * 16)
import io as _io
buf = _io.BytesIO()
with _zip.ZipFile(buf, "w") as z:
    z.writestr("word/document.xml", "<w:t>Password:</w:t></w:r><w:r><w:t>see the vault</w:t>")
assert b.secret_in(buf.getvalue()) == "", "XML tags after 'Password:' are not a credential"
buf = _io.BytesIO()
with _zip.ZipFile(buf, "w", _zip.ZIP_DEFLATED) as z:
    z.writestr("big.xml", "0" * (301 * 2**20))
assert "too large" in b.secret_in(buf.getvalue()), "zip bomb refused"
buf = _io.BytesIO()
with _zip.ZipFile(buf, "w") as z:
    z.writestr("ppt/slides/slide1.xml", "<a:t>Hello deck</a:t>")
(tmp / "d.pptx").write_bytes(buf.getvalue())
assert "Hello deck" in b.asset_text([tmp / "d.pptx"])

dl2 = tmp / "w2" / "deliver"; (dl2 / "a").mkdir(parents=True)
(dl2 / "a" / "b.txt").write_text("1"); (dl2 / "a-b.txt").write_text("2")
got = b.collect(dl2, tmp / "dest6")
assert sorted(x.name for x in got) == ["a-b-2.txt", "a-b.txt"], got

res = tmp / "r.md"
res.write_text("Answer.\nBender go!\n")
outside = tmp.parent / "evil.md"
outside.write_text("x")
logs = []
b.log = logs.append
b.upload(tmp / "run", outside, {"id": "d", "name": "n"}, "F")
assert logs[-1].startswith("refused"), logs
res.write_text('token "refresh_token": "1//abc"')
b.upload(tmp / "run", res, {"id": "d", "name": "n"}, "F")
assert logs[-1].startswith("upload blocked"), logs
cmd = b.claude_cmd("do it", ["Read"], Path("/W"), Path("/S/RESPONSE.md"))
assert cmd[1:5] == [str(b.RUNNER), "bender", "/S/RESPONSE.md", "do it"], "runs through run_agent.sh as job bender"
assert {"WebSearch", "WebFetch"} <= set(cmd[cmd.index("--tools") + 1:cmd.index("--allowedTools")]), "web tools on"
assert "--model" not in cmd and "--max-budget-usd" not in cmd, "model and budget come from the agent file"
b.LEDGER = tmp / "ledger.jsonl"
b.LEDGER.write_text('{"ts": "2026-01-01T00:00:00Z", "is_error": false}\nnot json\n{"ts": "2026-01-02T00:00:00Z", "is_error": true}\n')
assert b.ledger_line("2026-01-01T12:00:00Z") == {"ts": "2026-01-02T00:00:00Z", "is_error": True}
assert b.ledger_line("2026-02-01T00:00:00Z") == {}, "no line for this run = treated as failed"
# R2: triggers queued behind a long run are caught up, oldest first, beyond the 60-min lookback.
b.log = logs.append
now_ = dt.datetime.now(dt.timezone.utc)
q_old = {**doc, "id": "q1", "parents": ["D0"], "modifiedByMeTime": (now_ - dt.timedelta(minutes=100)).isoformat()}
q_new = {**doc, "id": "q2", "parents": ["D0"], "modifiedByMeTime": (now_ - dt.timedelta(minutes=50)).isoformat()}
qt = {"q1": b"Older.\nBender go!\n", "q2": b"Newer.\nBender go!\n"}
s_ = state(); s_.update(count=0, scanned_to=(now_ - dt.timedelta(minutes=110)).isoformat()); b.STATE.write_text(json.dumps(s_))
nq = len(fired)
b.tick(False, 60, FakeDrive([q_new, q_old], qt, folders=folders), runner)
b.tick(False, 60, FakeDrive([q_new, q_old], qt, folders=folders), runner)
assert [x[0] for x in fired[nq:]] == ["q1", "q2"], ("oldest first, and the older one is not lost", fired[nq:])
b.tick(False, 60, FakeDrive([q_new, q_old], qt, folders=folders), runner)
assert state()["scanned_to"] > (now_ - dt.timedelta(minutes=1)).isoformat(), "a full pass moves the marker"

# R3: one unreadable folder above one doc does not stop detection of the others.
class BadDrive(FakeDrive):
    def get(self, fileId, **k):
        if fileId == "BAD":
            return Call(PermissionError("403"))
        return super().get(fileId, **k)
got, _ = b.candidates(BadDrive([{**doc, "id": "b1", "parents": ["BAD"]}, {**doc, "id": "b2", "parents": ["D0"]}], {},
                               folders=folders), "F", dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc))
assert [f["id"] for f in got] == ["b2"], got

# R4: upload re-checks that the target folder is still below the Bender folder.
b.WRITE_AUTH_FILE = tmp / "write-token.json"; b.WRITE_AUTH_FILE.write_text("{}")
b.svc = lambda token, scope: FakeDrive([], {}, folders=folders)
res.write_text("A clean answer.\n")
(tmp / "run4").mkdir()
b.upload(tmp / "run4", res, {"id": "d", "name": "n"}, "O")
assert logs[-1].startswith("upload blocked"), logs[-1]
b.upload(tmp / "run4", res, {"id": "d", "name": "n"}, "X2")
assert logs[-1].startswith("upload blocked"), "a folder under a shared folder is refused too"

# R4: a run that exits 0 without a ledger line is not uploaded, and nothing it started outlives it.
(fake / "runner.sh").write_text("""#!/bin/bash
root="$(dirname "$2")"
res="$(/usr/bin/python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["result_md"])' "$root/TASK.json")"
echo "note" > "$res"
sed -i '' 's/- \\[ \\]/- [x]/' "$2"
(sleep 3178 >/dev/null 2>&1 &)
exit 0
""")
b.RUNNER, b.LEDGER, b.RUN_TIMEOUT_S = fake / "runner.sh", tmp / "ledger-empty.jsonl", 20
r4 = b.run({"id": "t4", "name": "no ledger", "parents": ["F"]}, "p", "F")
_t.sleep(0.5)
assert not subprocess.run(["pgrep", "-f", "sleep 3178"], capture_output=True, text=True).stdout.strip(), \
    "a child of a clean run must be killed"
assert "not uploaded" in logs[-1] and "error" in logs[-1] and "checklist" not in logs[-1], logs[-1]
assert not (r4 / "UPLOADED.json").exists()
b.upload_retry(r4)
assert logs[-1].startswith("refused"), ("retry of a run without a clean ledger line is refused", logs[-1])

print(f"OK: {len(cases)} trigger cases, gate 10 cases, parent walk 13, tick 19 cases, collect 7 cases, sandbox/env 8 checks, secret_in 3, asset_text 1, 7 secret shapes, timeout kill, runner cmd 3, ledger 2, upload 2 refusals, catch-up 3, unreadable folder 1, upload re-check 2, clean-run kill + ledger 4")
