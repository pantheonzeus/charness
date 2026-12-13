#!/usr/bin/env bash
# Every guard hook fails closed at the harness level: without onFailure "block", a guard that cannot start
# or times out lets the call through (probed on CLI 2.1.332, 2026-12-08 for the send gate; extended to the
# other guards 2026-12-13). The guards' own fail-open-on-parse choices stay inside the scripts.
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
python3 - "$REPO/.claude/settings.json" <<'PY'
import json, sys
GUARDS = ("write-boundary.sh", "egress-guard.sh", "send-gate.sh", "commit_guard.py", "nesting-guard.sh")
hooks = [h for m in json.load(open(sys.argv[1]))["hooks"]["PreToolUse"] for h in m["hooks"]]
fail = 0
for g in GUARDS:
    found = [h for h in hooks if g in h.get("command", "")]
    if not found or any(h.get("onFailure") != "block" for h in found):
        print(f"FAIL: {g} must be registered with onFailure: block")
        fail += 1
print(f"guards-fail-closed: {len(GUARDS) - fail} passed, {fail} failed")
sys.exit(1 if fail else 0)
PY
