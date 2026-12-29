#!/usr/bin/env python3
"""Stale-fact sweep for the memory dir (MEMORY.md index + one file per fact).

A memory is a claim that was true when written. This lists the ones to re-check:
  - expired:     metadata.valid_until is in the past
  - unverified:  no verification within the window (project 30 d; feedback, user, reference 180 d),
                 dated by metadata.last_verified, else metadata.modified, else the file's mtime
  - unindexed:   a memory file MEMORY.md does not list (it is never injected)
  - dangling:    a MEMORY.md line pointing at a file that does not exist
  - superseded:  a file with metadata.superseded_by that MEMORY.md still lists, or whose target is missing
  - unconsolidated: a body that still carries an inline revision (**Correction**, **Update**, **Outcome**,
                 **Resolved**, "supersedes"/"superseded") above its `## Superseded` section
  - unscoped:    a feedback memory with no `**How to apply:**` line saying which tasks the rule governs
  - untallied:   a feedback memory with no metadata.enforced_by (`prose`, or the repo path that enforces it)
  - unenforced:  a feedback memory whose enforced_by path is gone, or no longer holds the text after `#`
  - promote:     a feedback memory still enforced by `prose` whose metadata.recurred lists 2 or more dates:
                 the correction came back, so make it a check if a machine can test it (change-manifest.md)

Supersession convention (Memora, arXiv 2604.20006: agents keep reusing invalidated memories):
  - The body states only what is true now. A retired claim moves to a closing `## Superseded` section as
    `- YYYY-MM-DD: <old claim> → <what replaced it>`, so it stays auditable but never reads as current.
  - A whole memory replaced by another gets `superseded_by: <name>` under `metadata:` and leaves MEMORY.md.
  - A feedback rule names its scope in `**How to apply:**`. A preference given for one kind of task (skip a
    confirmation, relax a check) never widens to others. (The Memory Trap, arXiv 2611.07554: memories from
    benign low-stakes sessions led agents to skip confirmation and weaken tests on high-stakes tasks.)
  - The consolidation pass (resources/skills/vault-hygiene/memory-consolidation, scripts/memory_dream.py)
    clears both flags.

  python3 scripts/memory_sweep.py           full report
  python3 scripts/memory_sweep.py --brief   one line, or nothing when clean (the SessionStart hook)
  python3 scripts/memory_sweep.py --selftest   the flags on a fixture memory dir

Verifying a memory = re-checking the fact, then setting `last_verified: YYYY-MM-DD` under `metadata:`.
Stdlib only.
"""
import datetime as dt
import os
import re
import sys
from pathlib import Path

PROJECT = os.environ.get("CLAUDE_PROJECT_DIR") or str(Path(__file__).resolve().parent.parent)
MEMORY = Path.home() / ".claude" / "projects" / PROJECT.replace("/", "-") / "memory"
WINDOW = {"project": 30}
DEFAULT_WINDOW = 180
HOW_TO_APPLY = re.compile(r"^\*\*How to apply:?\*\*", re.M)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
REVISION = re.compile(r"^[ \t]*\*\*(Correction|Update|Outcome|Resolved)\b|\bsupersed(es|ed)\b", re.I | re.M)


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    return dict(re.findall(r"^[ \t]*(\w+):[ \t]*\"?(.*?)\"?[ \t]*$", m.group(1), re.M)) if m else {}


def day(value):
    try:
        return dt.date.fromisoformat(value[:10])
    except (TypeError, ValueError):
        return None


def unconsolidated(text):
    """Inline revisions in the body above `## Superseded` (frontmatter and that section excluded)."""
    body = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    current = re.split(r"^## Superseded\b", body, maxsplit=1, flags=re.M)[0]
    return sorted({m.group(0).strip("* \t").lower() for m in REVISION.finditer(current)})


def enforcement(name, fm, project, text=""):
    """(flag, line) for a feedback memory's enforced_by / recurred, or None when nothing is due.
    recurred is read from the raw frontmatter, so both `[a, b]` and an indented `- date` list count."""
    enforced = fm.get("enforced_by", "").split(" #")[0].strip().strip("\"'")
    block = re.search(r"^[ \t]*recurred:(.*(?:\n[ \t]+-.*)*)", text.split("\n---", 1)[0], re.M)
    dates = set(DATE.findall(block.group(1))) if block else set()
    if not enforced:
        return "untallied", f"{name} (no enforced_by)"
    if enforced == "prose":
        return ("promote", f"{name} (recurred {len(dates)}x, still prose)") if len(dates) >= 2 else None
    path, _, needle = enforced.partition("#")
    target = Path(project) / path
    try:
        found = (not path.startswith("/") and ".." not in path and target.is_file()
                 and (not needle or needle in target.read_text(errors="ignore")))
    except OSError:
        found = False
    return None if found else ("unenforced", f"{name} (enforced_by {enforced}: not found)")


def sweep(today=None, memory=None, project=None):
    today, memory, project = today or dt.date.today(), memory or MEMORY, project or PROJECT
    index = (memory / "MEMORY.md").read_text() if (memory / "MEMORY.md").exists() else ""
    linked = set(re.findall(r"\]\(([^)]+\.md)\)", index))
    found = {"expired": [], "unverified": [], "unindexed": [], "dangling": sorted(l for l in linked if not (memory / l).exists()),
             "superseded": [], "unconsolidated": [], "unscoped": [], "untallied": [], "unenforced": [], "promote": []}
    for f in sorted(memory.glob("*.md")):
        if f.name == "MEMORY.md":
            continue
        text = f.read_text()
        fm = frontmatter(text)
        by = fm.get("superseded_by", "")
        if by:
            if not (memory / f"{by.removesuffix('.md')}.md").exists():
                found["superseded"].append(f"{f.name} (superseded_by {by}: no such memory)")
            if f.name in linked:
                found["superseded"].append(f"{f.name} (superseded by {by}, still in MEMORY.md)")
            continue
        marks = unconsolidated(text)
        if marks:
            found["unconsolidated"].append(f"{f.name} ({', '.join(marks)})")
        if fm.get("type") == "feedback" and not HOW_TO_APPLY.search(text):
            found["unscoped"].append(f.name)
        flag = enforcement(f.name, fm, project, text) if fm.get("type") == "feedback" else None
        if flag:
            found[flag[0]].append(flag[1])
        until = day(fm.get("valid_until", ""))
        if until and until < today:
            found["expired"].append(f"{f.name} (valid until {until})")
        checked = day(fm.get("last_verified", "")) or day(fm.get("modified", "")) or \
            dt.date.fromtimestamp(f.stat().st_mtime)
        window = WINDOW.get(fm.get("type", ""), DEFAULT_WINDOW)
        if (today - checked).days > window:
            found["unverified"].append(f"{f.name} ({fm.get('type', '?')}, last checked {checked}, window {window} d)")
        if f.name not in linked:
            found["unindexed"].append(f.name)
    return found


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        mem, repo = Path(d) / "memory", Path(d) / "repo"
        mem.mkdir()
        repo.mkdir()
        (repo / "guard.sh").write_text("deny publish_version\n")
        rules = {"a": "", "b": "enforced_by: prose\n  recurred: [2026-12-01]",
                 "c": "enforced_by: prose\n  recurred: [2026-12-01, 2026-12-20]",
                 "d": "enforced_by: guard.sh#publish_version", "e": "enforced_by: guard.sh#publish_files",
                 "f": "enforced_by: gone.sh", "g": "enforced_by: prose\n  recurred:\n    - 2026-12-01\n    - 2026-12-20",
                 "h": "enforced_by: \"prose\"  # until a lint exists", "i": "enforced_by: /etc/sudoers#x"}
        for n, extra in rules.items():
            (mem / f"{n}.md").write_text(f"---\nname: {n}\nmetadata:\n  type: feedback\n  {extra}\n---\n\n"
                                         "Rule.\n\n**How to apply:** always.\n")
        (mem / "MEMORY.md").write_text("".join(f"- [{n}]({n}.md)\n" for n in rules))
        got = sweep(dt.date.today(), mem, repo)
    want = {"untallied": ["a.md (no enforced_by)"],
            "promote": ["c.md (recurred 2x, still prose)", "g.md (recurred 2x, still prose)"],
            "unenforced": ["e.md (enforced_by guard.sh#publish_files: not found)", "f.md (enforced_by gone.sh: not found)",
                           "i.md (enforced_by /etc/sudoers#x: not found)"]}
    bad = [f"{k}: got {got[k]}, want {v}" for k, v in want.items() if got[k] != v]
    print("\n".join(bad) if bad else f"selftest OK ({len(rules)} memories)")
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    found = sweep()
    n = {k: len(v) for k, v in found.items()}
    if "--brief" in argv:
        if any(n.values()):
            print("Memory sweep: " + ", ".join(f"{v} {k}" for k, v in n.items() if v) +
                  ". Re-check before relying on them: python3 scripts/memory_sweep.py" +
                  ("; consolidate: resources/skills/vault-hygiene/memory-consolidation"
                   if n["superseded"] or n["unconsolidated"] else "") +
                  ("; promote = a correction that came back: make it a check (_shared/change-manifest.md)"
                   if n["promote"] else ""))
        return 0
    print(f"# Memory sweep — {MEMORY}\n")
    for k, items in found.items():
        print(f"## {k} ({len(items)})")
        for i in items:
            print(f"- {i}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
