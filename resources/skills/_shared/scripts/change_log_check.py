#!/usr/bin/env python3
"""Every CHANGE_LOG.md entry from 2026-12-25 on names the test that proves it (change-manifest.md, step 1).

  change_log_check.py check      the real CHANGE_LOG.md; exit 1 on an entry without a valid Test line
  change_log_check.py selftest   the rules on fake entries

A valid line is `- **Test:** ` followed by backticked repo paths (a backticked token with a `/`; `::case` after it
names the case). Each is a file that a check runs: named in scripts/check.sh, under .claude/hooks/tests/, or the
regression probes. Or `none — <why, at least 20 characters>`: allowed so an untestable change is visible instead
of faked; check prints how many there are. Only the first Test line of an entry counts.
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
CHANGE_LOG = REPO / "resources" / "skills" / "_shared" / "CHANGE_LOG.md"
CUTOFF = "2026-12-25"
HEAD = re.compile(r"^## (\d{4}-\d{2}-\d{2})\b.*$", re.M)
TEST = re.compile(r"^- \*\*Test:\*\*(.*)$", re.M)
NONE = re.compile(r"^\s*none\s*[—-]+\s*(.{20,})$")
RUNNERS = ("scripts/check.sh",)
TEST_DIRS = (".claude/hooks/tests/",)
PROBES = "resources/skills/workflow-ops/run-forensics/evals/regression.json"


def entries(text):
    """[(date, heading, body)] for every '## YYYY-MM-DD' entry."""
    heads = list(HEAD.finditer(text))
    return [(m.group(1), m.group(0)[3:], text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)])
            for i, m in enumerate(heads)]


def problems(text, repo=REPO, cutoff=CUTOFF):
    """(errors, untested headings) for entries dated on or after cutoff."""
    errs, untested = [], []
    for date, head, body in entries(text):
        if date < cutoff:
            continue
        lines = TEST.findall(body)
        if not lines:
            errs.append(f"{head[:80]}: no '- **Test:**' line")
            continue
        val = lines[0].strip()
        if NONE.match(val):
            untested.append(head)
            continue
        if re.match(r"\s*none\b", val):
            errs.append(f"{head[:80]}: 'none' needs a reason of at least 20 characters")
            continue
        paths = [p.split("::")[0] for p in re.findall(r"`([^`]+)`", val) if "/" in p.split("::")[0]]
        if not paths:
            errs.append(f"{head[:80]}: Test names no backticked path (or 'none — <why>')")
        runners = "".join((repo / r).read_text() for r in RUNNERS if (repo / r).is_file())
        for p in paths:
            if p.startswith("/") or ".." in p or not (repo / p).is_file():
                errs.append(f"{head[:80]}: Test path is not a file in the repo: {p}")
            elif not (p in runners or p.startswith(TEST_DIRS) or p == PROBES):
                errs.append(f"{head[:80]}: no check runs {p} (scripts/check.sh, .claude/hooks/tests/, regression probes)")
    return errs, untested


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        (repo / "t").mkdir()
        (repo / "t" / "x.test.sh").write_text("")
        (repo / "t" / "orphan.py").write_text("")
        (repo / "scripts").mkdir()
        (repo / "scripts" / "check.sh").write_text("bash t/x.test.sh\n")
        cases = [
            ("## 2026-12-24 — old\n- **Trigger:** x\n", 0, 0),
            ("## 2026-12-25 — no test line\n- **Trigger:** x\n", 1, 0),
            ("## 2026-12-25 — good\n- **Test:** `t/x.test.sh::case 3`\n", 0, 0),
            ("## 2026-12-26 — missing path\n- **Test:** `t/nope.sh`\n", 1, 0),
            ("## 2026-12-26 — escape\n- **Test:** `../etc/passwd`\n", 1, 0),
            ("## 2026-12-26 — no path\n- **Test:** it works\n", 1, 0),
            ("## 2026-12-26 — untestable\n- **Test:** none — a wording change no check can see\n", 0, 1),
            ("## 2026-12-26 — lazy none\n- **Test:** none — later\n", 1, 0),
            ("## 2026-12-26 — not run\n- **Test:** `t/orphan.py`\n", 1, 0),
            ("## 2026-12-26 — a directory\n- **Test:** `t/`\n", 1, 0),
            ("## 2026-12-26 — words around\n- **Test:** `t/x.test.sh` step `change log`\n", 0, 0),
            ("## 2026-12-27 — b\n- **Test:** `t/x.test.sh`\n## 2026-12-26 — a\n- **Trigger:** y\n", 1, 0),
        ]
        bad = []
        for text, want_err, want_none in cases:
            errs, untested = problems(text, repo)
            if (len(errs), len(untested)) != (want_err, want_none):
                bad.append(f"{text.splitlines()[0]}: got {len(errs)} errors, {len(untested)} untested; {errs}")
    print("\n".join(bad) if bad else f"selftest OK ({len(cases)} cases)")
    return not bad


def check():
    errs, untested = problems(CHANGE_LOG.read_text())
    for e in errs:
        print(e)
    print(f"change log: {len(errs)} error(s), {len(untested)} entr{'y' if len(untested) == 1 else 'ies'} "
          f"marked untestable since {CUTOFF}")
    return not errs


if __name__ == "__main__":
    mode = sys.argv[1:2]
    ok = selftest() if mode == ["selftest"] else check() if mode == ["check"] else None
    if ok is None:
        sys.exit(__doc__)
    sys.exit(0 if ok else 1)
