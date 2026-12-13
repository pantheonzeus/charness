#!/usr/bin/env bash
# Regression test for verdict_sweep.py's evidence rule: a verdict-judge or scout run that names a skill
# is not use of it (2026-12-08: the judge kept getting earlier judge runs as its only evidence).
# Hermetic: the script runs from a mirror repo in a temp dir.
# Run: bash .claude/hooks/tests/verdict-sweep.test.sh   (exit 0 = all pass)
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
fail=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1 (got $2, want $3)"; fail=1; fi; }

S="$T/resources/skills"
mkdir -p "$S/_shared/scripts" "$S/workflow-ops/living-plan" "$S/workflow-ops/harness-upgrade-scout" "$T/output/.runs"
cp "$REPO/resources/skills/_shared/scripts/verdict_sweep.py" "$S/_shared/scripts/"
touch "$S/workflow-ops/living-plan/SKILL.md" "$S/workflow-ops/harness-upgrade-scout/SKILL.md"
cat > "$S/_shared/CHANGE_LOG.md" <<'X'
# Change log

## 2026-01-01 — plan change
- **Files touched:** `living-plan/SKILL.md`
- **Verdict:** pending

## 2026-01-01 — scout change
- **Files touched:** `harness-upgrade-scout/SKILL.md`
- **Verdict:** pending
X
run() { mkdir -p "$T/output/.runs/$1"; printf '# %s\nUsing `%s`.\n' "$1" "$2" > "$T/output/.runs/$1/RESPONSE.md"; }
state() { python3 "$S/_shared/scripts/verdict_sweep.py" --json | python3 -c "
import json, sys
print(next(r['state'] for r in json.load(sys.stdin)['rows'] if r['title'].endswith('$1')))"; }

run 20260102-083000-verdict-judge living-plan
check "judge run naming a skill is not use of it" "$(state 'plan change')" NO-USE-YET
run 20260102-090000-harness-upgrade-scout living-plan
check "scout run naming another skill is not use of it" "$(state 'plan change')" NO-USE-YET
run 20260103-090000-harness-upgrade-scout harness-upgrade-scout
check "scout run is use of its own skill" "$(state 'scout change')" READY
run 20260103-100000-plan-runner living-plan
check "a real job run is still use" "$(state 'plan change')" READY

exit $fail
