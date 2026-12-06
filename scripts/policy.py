#!/usr/bin/env python3
"""Policy query — ask the real hooks what they would decide, without changing enforcement (2026-11-29).

The write, egress and scope rules live in .claude/hooks/ (write-boundary.sh, egress-guard.sh) and in each
.claude/agents/<name>.md `write_scopes:`. This tool does not restate them; it runs those hooks on a synthetic
call against a mirror repo (agent files copied in, so a deny is logged to the mirror, never to the real
output/.runs/_forensics/hooks.jsonl) and reports allow or deny with the hook's own reason.

  python3 scripts/policy.py can-write WHO PATH     WHO = main | job:<agent> | agent:<subagent type>
  python3 scripts/policy.py can-fetch URL_OR_QUERY
  python3 scripts/policy.py matrix                 every agent file × sample paths, plus main and an unscoped subagent

Each run starts with a deny canary: the hooks fail open, so a broken payload or a missing jq would read as
"allow". If the canary is allowed, the tool exits 2 and answers nothing.

Scope (printed with every answer): Write/Edit/MultiEdit/NotebookEdit through write-boundary.sh, WebFetch/
WebSearch through egress-guard.sh, on the paths or targets you give. NOT covered: writes made through Bash
(sandbox), scripts/vault_api.py (its own scope check), code_mode jobs, the send gate, the `confirmed:` content
rule, and settings.json permission rules. An answer is what the hook decides for that one call, not a proof
about every possible call.
"""
import json, os, pathlib, shutil, subprocess, sys, tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
HOOKS = REPO / ".claude" / "hooks"
AGENTS = REPO / ".claude" / "agents"
SCOPE = ("scope: Write/Edit via write-boundary.sh, WebFetch/WebSearch via egress-guard.sh. Not covered: Bash writes, "
         "vault_api.py, code_mode jobs, send gate, the confirmed: rule, settings.json permissions.")


def mirror():
    fake = pathlib.Path(tempfile.mkdtemp(prefix="cbrain-policy-")).resolve()
    (fake / ".claude" / "agents").mkdir(parents=True)
    for f in AGENTS.glob("*.md"):
        shutil.copy2(f, fake / ".claude" / "agents" / f.name)
    subprocess.run(["git", "init", "-q", str(fake)], check=False)
    email = subprocess.run(["git", "-C", str(REPO), "config", "--get", "charness.publicEmail"],
                           capture_output=True, text=True).stdout.strip()
    if email:
        subprocess.run(["git", "-C", str(fake), "config", "charness.publicEmail", email], check=False)
    return fake


def run_hook(hook, payload, fake, job=""):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(fake))
    env.pop("CBRAIN_JOB", None)
    if job:
        env["CBRAIN_JOB"] = job
    out = subprocess.run(["bash", str(HOOKS / hook)], input=json.dumps(payload), capture_output=True, text=True, env=env)
    try:
        dec = json.loads(out.stdout)["hookSpecificOutput"]
        return dec.get("permissionDecision", "allow"), dec.get("permissionDecisionReason", "")
    except (ValueError, KeyError, TypeError):
        return "allow", ""


def write(who, path, fake):
    p = os.path.expanduser(path)
    p = os.path.abspath(p if os.path.isabs(p) else REPO / p)
    for real, mirrored in ((REPO, fake), (REPO.parent / "case-study", fake.parent / "case-study")):
        if p == str(real) or p.startswith(str(real) + os.sep):   # the hook derives both zones from CLAUDE_PROJECT_DIR
            p = str(mirrored) + p[len(str(real)):]
            break
    payload = {"tool_name": "Write", "cwd": str(fake), "tool_input": {"file_path": p, "content": "x"}}
    job = ""
    if who.startswith("job:"):
        job = who[4:]
        if not (AGENTS / f"{job}.md").is_file():  # the hook would fall back to the repo zones and say ALLOW
            sys.exit(f"policy: no agent file .claude/agents/{job}.md, so there is no job '{job}'; no answer given.")
    elif who.startswith("agent:"):
        payload["agent_type"] = who[6:]
    elif who != "main":
        sys.exit(f"WHO must be main, job:<agent> or agent:<type>, not {who!r}")
    return run_hook("write-boundary.sh", payload, fake, job)


def fetch(target, fake):
    key = "url" if "://" in target else "query"
    tool = "WebFetch" if key == "url" else "WebSearch"
    return run_hook("egress-guard.sh", {"tool_name": tool, "tool_input": {key: target}}, fake)


def canary(fake):
    if not shutil.which("jq"):
        sys.exit("policy: jq is not installed, so the hooks would fail open; no answer given.")
    w, _ = write("main", "/etc/cbrain-policy-canary", fake)
    f, _ = fetch("https://example.com/?a=someone@example.org", fake)
    if w != "deny" or f != "deny":
        print(f"policy: deny canary failed (write={w}, fetch={f}); the hooks are failing open here. No answer given.")
        sys.exit(2)


def scopes_of(who):
    name = who.split(":", 1)[1] if ":" in who else ""
    f = AGENTS / f"{name}.md"
    if not name or not f.is_file():
        return "-"
    out, fm, on = [], 0, False
    for line in f.read_text().splitlines():
        if line.strip() == "---":
            fm += 1
            continue
        if fm != 1:
            continue
        if line.startswith("write_scopes:"):
            on = True
        elif on and line.lstrip().startswith("- ") and line[:1].isspace():
            out.append(line.strip()[2:].strip("\"'"))
        else:
            on = False
    return " ".join(out) or "-"


SAMPLES = ["cbrain/projects/X.md", "cbrain/Clients/X.md", "output/x.md", "output/.runs/x/RESPONSE.md",
           "scripts/x.py", ".claude/hooks/x.sh", "Charter.md",
           f"~/.claude/projects/{str(REPO).replace('/', '-')}/memory/x.md", "~/.zshrc"]


def main(argv):
    if len(argv) < 2 or argv[1] not in ("can-write", "can-fetch", "matrix"):
        sys.exit(__doc__)
    fake = mirror()
    try:
        canary(fake)
        if argv[1] == "can-write" and len(argv) == 4:
            d, why = write(argv[2], argv[3], fake)
            print(f"{d.upper()}  {argv[2]} → {argv[3]}" + (f"\n  {why}" if why else ""))
        elif argv[1] == "can-fetch" and len(argv) == 3:
            d, why = fetch(argv[2], fake)
            print(f"{d.upper()}  {argv[2]}" + (f"\n  {why}" if why else ""))
        elif argv[1] == "matrix":
            whos = ["main", "agent:general-purpose"] + [f"job:{f.stem}" for f in sorted(AGENTS.glob("*.md"))]
            for i, s in enumerate(SAMPLES, 1):
                print(f"[{i}] {s}")
            print("who\t" + "\t".join(f"[{i}]" for i in range(1, len(SAMPLES) + 1)) + "\twrite_scopes")
            for who in whos:
                cells = ["✓" if write(who, s, fake)[0] == "allow" else "·" for s in SAMPLES]
                print(who + "\t" + "\t".join(cells) + "\t" + scopes_of(who))
            print("✓ = the hook allows a Write to that one sample file · = denied for that one path. A job may still")
            print("write elsewhere in the same folder: its write_scopes column is the full allow-list (empty = repo zones).")
        else:
            sys.exit(__doc__)
        print(SCOPE)
    finally:
        shutil.rmtree(fake, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv)
