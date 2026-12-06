#!/usr/bin/env python3
"""Contradicts lint (2026-11-29): a `> [!warning] Contradicts "..."` callout in a vault note must rest on a
source that states something different, not on a search that came up empty.

For each callout, the finding block is the callout, the lines above it back to the start of its bullet, and
the bullet's indented lines below it.
A callout fails when that block
  NO-SOURCE  carries no http(s) link, or
  NOT-FOUND  says the claim was only not found ("not found", "could not be located", "not located",
             "unverified", "withdrawn", "no source"). A not-found is "not located, unverified", never a
             contradiction (research/deep-topic-build step 9b).
Why: on 2026-11-29 a research run put a Contradicts callout under scores it had merely failed to find. The
finding carried an arXiv link, so a URL rule alone would have passed it.

Usage: python3 contradicts_lint.py [FILE_OR_DIR ...]   (default: the repo's cbrain/)
Last line: `callouts=<n> no_source=<a> not_found=<b> blockers=<a+b>`. Exit 0 iff blockers == 0. Edits nothing.
"""
import pathlib, re, sys

REPO = pathlib.Path(__file__).resolve().parents[5]
CALLOUT = re.compile(r"^\s*>\s*\[!warning\]\s*Contradicts", re.I)
BULLET = re.compile(r"^\s*([-*]|\d+\.)\s")
URL = re.compile(r"https?://")
NOT_FOUND = re.compile(r"not (?:be )?found|could not be (?:found|located)|not located|unverified|withdrawn|no source", re.I)


def files(args):
    for a in args or [str(REPO / "cbrain")]:
        p = pathlib.Path(a)
        if p.is_dir():
            yield from (q for q in p.rglob("*.md") if not any(part.startswith(".") for part in q.parts))
        elif p.suffix == ".md":
            yield p


def check(path):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out = []
    for i, line in enumerate(lines):
        if not CALLOUT.match(line):
            continue
        block = [line]
        for j in range(i - 1, -1, -1):
            prev = lines[j]
            if not prev.strip() or prev.lstrip().startswith("#"):
                break
            block.append(prev)
            if BULLET.match(prev):
                break
        for nxt in lines[i + 1:]:  # the bullet's indented continuation (a source line may follow the callout)
            if not nxt.strip() or not nxt[:1].isspace() or BULLET.match(nxt):
                break
            block.append(nxt)
        text = "\n".join(block)
        if not URL.search(text):
            out.append(("NO-SOURCE", i + 1))
        elif NOT_FOUND.search(text):
            out.append(("NOT-FOUND", i + 1))
        else:
            out.append(("OK", i + 1))
    return out


if __name__ == "__main__":
    n = a = b = 0
    for f in files(sys.argv[1:]):
        for kind, ln in check(f):
            n += 1
            if kind == "OK":
                continue
            a += kind == "NO-SOURCE"
            b += kind == "NOT-FOUND"
            try:
                shown = f.resolve().relative_to(REPO)
            except ValueError:
                shown = f
            print(f"{kind:9} {shown}:{ln}")
    print(f"callouts={n} no_source={a} not_found={b} blockers={a + b}")
    sys.exit(0 if a + b == 0 else 1)
