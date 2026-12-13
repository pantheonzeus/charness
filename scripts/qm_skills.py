#!/usr/bin/env python3
"""Work skills for the team's qm deployment, exported as a skill pack (2026-12-06).

qm imports skills from a git repository of SKILL.md folders, pinned to a commit (qm docs/skill-registry.md). This
script writes that repository's content from the skill library: the work method skills, converted to the Agent
Skills spec by spec_export.py, each with a note on what does not exist outside this harness, plus the
harness-guardrails skill (resources/qm/) and the organization instructions to paste into qm's settings.

  python3 scripts/qm_skills.py list            every library skill: in or out, with the reason
  python3 scripts/qm_skills.py export DIR      write the pack into DIR (a checkout of the pack repository)
  python3 scripts/qm_skills.py selftest

In: every skill in IN_CATEGORIES, plus IN_EXTRA. Out: everything else (LinkedIn, career and personal skills, vault
mechanics, local loops), plus OUT with its reason. Bundled scripts are dropped: they need this repository.
The gate refuses the whole export when any exported text names a Clients/ note or alias, a personal skill,
an internal channel or a tagged class (outbound_gate public mode); nothing is written then. Findings a person
reviewed as not client data sit, as exact lines bound to the file's hash, in the employer pack's qm-gate-reviewed.txt.
DIR must be empty or an earlier export (.qm-skill-pack marker), never this repository; .git* entries are kept.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import employer  # noqa: E402
import outbound_gate  # noqa: E402
import vault_slice  # noqa: E402

SKILLS = REPO / "resources" / "skills"
QM = REPO / "resources" / "qm"
SPEC_EXPORT = SKILLS / "vault-hygiene" / "skill-library-maintenance" / "scripts" / "spec_export.py"
PYYAML = "pyyaml==6.0.2"
IN_CATEGORIES = {"strategy", "business-design", "service-design", "technology", "sales"}
IN_EXTRA = {"communication-architecture", "deep-research"}
OUT = {
    "pursuit-deal-tracking": "a ledger kept in the private vault by a local script",
    "client-follow-through": "runs a local script over the vault and mail",
}
PERSONAL = ("linkedin-", "career-campaign-review", "campaign-week", "role-scout")
SHARED = ("evidence-gate.md", "self-evolution.md")
REVIEWED = "qm-gate-reviewed.txt"
MARKER = ".qm-skill-pack"
DROP_DIRS = {"scripts", "__pycache__"}
TEXT = {".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".html"}
ADAPTER = ("> **Running in the team workspace.** This skill comes from a personal harness. Its vault (`cbrain/`), "
           "`output/` and `STATE_ROOT` paths, local scripts and scheduled jobs do not exist here: write deliverables "
           "as files in this conversation, skip steps that write to the vault, and read shared modules "
           "(`_shared/...`) in the `harness-guardrails` skill. The method and its quality bars apply unchanged.\n\n")


def library():
    return {p.parent.name: p.parent for p in sorted(SKILLS.glob("*/*/SKILL.md")) if not p.parts[-3].startswith("_")}


def verdict(slug, folder):
    category = folder.parent.name
    if slug.startswith(PERSONAL):
        return False, "personal: never leaves this harness"
    if slug in OUT:
        return False, OUT[slug]
    if category in IN_CATEGORIES or slug in IN_EXTRA:
        return True, f"work method ({category})"
    return False, f"{category}: local loop, vault mechanics or personal"


def selection():
    return [(slug, folder, *verdict(slug, folder)) for slug, folder in library().items()]


def scan(root):
    terms = vault_slice.client_terms()
    personal = re.compile("|".join(r"(?<![\w-])" + re.escape(p) for p in PERSONAL), re.I)
    findings = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT or ".git" in path.parts:
            continue
        text = path.read_text(errors="ignore")
        tag = f"@{hashlib.sha256(text.encode()).hexdigest()[:12]}"
        rel = path.relative_to(root)
        found = [f"names {t}" for t in terms if vault_slice.named(t, text)]
        found += [f"names personal skill {m}" for m in sorted(set(personal.findall(text)))]
        found += outbound_gate.scan(text, public=True)
        findings += [f"{rel}: {f}  {tag}" for f in found]
    return findings


def reviewed():
    """Findings a person reviewed as not client data, each bound to the file's hash: any change to that file
    blocks again. Kept in the employer pack (gitignored) because the lines name accounts."""
    f = employer.path(REVIEWED)
    lines = f.read_text().splitlines() if f.is_file() else []
    return {line.split("  #")[0].strip() for line in lines if line.strip() and not line.startswith("#")}


def safe_dest(dest):
    dest = dest.resolve()
    if dest == REPO or REPO in dest.parents or dest in REPO.parents:
        raise SystemExit(f"refused: {dest} is this repository or contains it")
    if dest.exists() and any(not p.name.startswith(".git") for p in dest.iterdir()) and not (dest / MARKER).is_file():
        raise SystemExit(f"refused: {dest} is not empty and has no {MARKER} marker from an earlier export")
    return dest


def adapt(skill_md):
    text = skill_md.read_text(encoding="utf-8")
    end = text.index("\n---\n", 4) + 5
    skill_md.write_text(text[:end] + "\n" + ADAPTER + text[end:].lstrip("\n"), encoding="utf-8")


def build(stage, picked):
    subprocess.run(["uv", "run", "-q", "--no-project", "--with", PYYAML, "python3", str(SPEC_EXPORT), "export",
                    *picked, "--out", str(stage)], check=True, stdout=subprocess.DEVNULL)
    for slug in picked:
        for d in [p for p in (stage / slug).rglob("*") if p.is_dir() and p.name in DROP_DIRS]:
            shutil.rmtree(d, ignore_errors=True)
        adapt(stage / slug / "SKILL.md")
    guard = stage / "harness-guardrails"
    shutil.copytree(QM / "harness-guardrails", guard)
    (guard / "references").mkdir(exist_ok=True)
    for name in SHARED:
        shutil.copyfile(SKILLS / "_shared" / name, guard / "references" / name)
    shutil.copyfile(QM / "org-instructions.md", stage / "ORG-INSTRUCTIONS.md")


def readme(picked, commit):
    lines = ["# Team work skills", "",
             f"Exported from the cbrain skill library at commit `{commit}` by `scripts/qm_skills.py`. "
             "Do not edit here: change the library and export again.", "",
             "Import into qm: Settings > Skill packs > Register this repository at a pinned commit, then Import. "
             "`ORG-INSTRUCTIONS.md` goes into Settings > Organization instructions.", "",
             f"{len(picked) + 1} skills: harness-guardrails, " + ", ".join(sorted(picked)) + "."]
    return "\n".join(lines) + "\n"


def export(dest):
    dest = safe_dest(Path(dest))
    picked = [slug for slug, _, ok, _ in selection() if ok]
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True,
                            text=True).stdout.strip() or "unknown"
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "pack"
        stage.mkdir()
        build(stage, picked)
        (stage / "README.md").write_text(readme(picked, commit))
        found = scan(stage)
        findings = [f for f in found if f not in reviewed()]
        if findings:
            print("\n".join(findings))
            print(f"BLOCKED: {len(findings)} finding(s); nothing written. Fix the skill, never the gate.")
            return 1
        dest.mkdir(parents=True, exist_ok=True)
        for old in dest.iterdir():
            if not old.name.startswith(".git"):
                shutil.rmtree(old) if old.is_dir() else old.unlink()
        for new in stage.iterdir():
            shutil.move(str(new), str(dest / new.name))
        (dest / MARKER).write_text("Written by cbrain scripts/qm_skills.py export; the next export replaces this folder.\n")
    size = sum(p.stat().st_size for p in dest.rglob("*") if p.is_file() and ".git" not in p.parts)
    print(f"OK: {len(picked) + 1} skills, {size} bytes → {dest} (library commit {commit}); "
          f"{len(found)} gate finding(s), all reviewed in the employer pack's {REVIEWED}")
    return 0


def selftest():
    rows = {slug: (ok, why) for slug, _, ok, why in selection()}
    checks = [
        (rows.get("linkedin-authentic-storytelling", (True,))[0] is False, "linkedin skills stay out"),
        (rows.get("role-scout", (True,))[0] is False, "role-scout stays out"),
        (rows.get("mail-triage", (True,))[0] is False, "local loops stay out"),
        (rows.get("contact-meeting-capture", (True,))[0] is False, "vault mechanics stay out"),
        (rows.get("pursuit-deal-tracking", (True,))[0] is False, "OUT list honoured"),
        (rows.get("strategic-options", (False,))[0] is True, "strategy in"),
        (rows.get("communication-architecture", (False,))[0] is True, "IN_EXTRA in"),
        (all(not s.startswith(PERSONAL) for s, (ok, _) in rows.items() if ok), "no personal skill in"),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "a").mkdir()
        (root / "a" / "SKILL.md").write_text("---\nname: a\ndescription: x\n---\nBody.\n")
        adapt(root / "a" / "SKILL.md")
        text = (root / "a" / "SKILL.md").read_text()
        checks.append((text.startswith("---\nname: a\ndescription: x\n---\n\n> **Running in the team workspace.**")
                       and text.endswith("Body.\n"), "adapter note sits after the frontmatter"))
        (root / "a" / "leak.md").write_text("See linkedin-viral-scheduler for posts.\n")
        first = [f for f in scan(root) if "linkedin-" in f]
        checks.append((bool(first), "gate catches a personal skill name"))
        (root / "a" / "leak.md").write_text("See linkedin-viral-scheduler for posts. Also linkedin-weekly-review.\n")
        again = [f for f in scan(root) if "linkedin-" in f]
        checks.append((first and not set(first) & set(again), "a reviewed finding does not cover a changed file"))
        for bad in (REPO, REPO.parent, REPO / "output"):
            try:
                safe_dest(bad)
                checks.append((False, f"export into {bad} refused"))
            except SystemExit:
                checks.append((True, f"export into {bad.name or bad} refused"))
        (root / "b").mkdir()
        (root / "b" / "keep.txt").write_text("x")
        try:
            safe_dest(root / "b")
            checks.append((False, "export into a foreign folder refused"))
        except SystemExit:
            checks.append((True, "export into a foreign folder refused"))
        (root / "b" / MARKER).write_text("")
        checks.append((safe_dest(root / "b") == (root / "b").resolve(), "export into an earlier export allowed"))
    failed = [msg for ok, msg in checks if not ok]
    for msg in failed:
        print(f"FAIL {msg}")
    print(f"qm_skills selftest: {len(checks) - len(failed)}/{len(checks)} passed")
    return 1 if failed else 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "list":
        for slug, folder, ok, why in selection():
            print(f"{'in ' if ok else 'out'}  {folder.parent.name}/{slug:42} {why}")
        return 0
    if cmd == "export" and len(argv) == 3:
        return export(argv[2])
    if cmd == "selftest":
        return selftest()
    print(__doc__)
    return 2


if __name__ == "__main__":
    os.chdir(REPO)
    sys.exit(main(sys.argv))
