#!/usr/bin/env bash
# Regression test for upgrades.py verify: an upgrade branch may add a hook test, never edit or delete an
# existing one (the tests are what verify judges the branch by; arXiv 2612.08369, 2026-12-08).
# Hermetic: verify() runs against a throwaway git repo standing in for the worktree.
# Run: bash .claude/hooks/tests/upgrade-verify.test.sh   (exit 0 = all pass)
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
fail=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1 (got $2, want $3)"; fail=1; fi; }

W="$T/wt"; mkdir -p "$W/.claude/hooks/tests"
git -C "$W" init -q && git -C "$W" config user.email t@t && git -C "$W" config user.name t
printf '#!/usr/bin/env bash\nexit 0\n' > "$W/.claude/hooks/tests/old.test.sh"
printf '#!/usr/bin/env bash\nexit 0\n' > "$W/.claude/hooks/tests/gone.test.sh"
git -C "$W" add -A && git -C "$W" commit -qm base
BASE="$(git -C "$W" rev-parse HEAD)"

errors() {   # verify's errors for the worktree's current changes, one per line (real changed(); no regression run)
  python3 - "$REPO/resources/skills/workflow-ops/harness-upgrade-scout/scripts" "$W" "$BASE" "$T" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import upgrades as u
u.meta = lambda tid: (Path(sys.argv[4]), {"worktree": sys.argv[2], "base": sys.argv[3]})
u.regress = lambda *a: None
print("\n".join(u.verify("t")))
PY
}

printf '#!/usr/bin/env bash\nexit 0\n' > "$W/.claude/hooks/tests/new.test.sh"
check "adding a hook test is allowed" "$(errors | grep -c frozen)" 0
printf '#!/usr/bin/env bash\nexit 0 # weakened\n' > "$W/.claude/hooks/tests/old.test.sh"
check "editing an existing hook test is refused" "$(errors | grep -c 'old.test.sh: existing hook tests are frozen')" 1
rm "$W/.claude/hooks/tests/gone.test.sh"
check "deleting an existing hook test is refused" "$(errors | grep -c 'gone.test.sh: existing hook tests are frozen')" 1
git -C "$W" checkout -q -- .claude/hooks/tests && git -C "$W" mv .claude/hooks/tests/old.test.sh .claude/hooks/tests/renamed.test.sh
printf '#!/usr/bin/env bash\nexit 0 # weakened\n' > "$W/.claude/hooks/tests/renamed.test.sh"
git -C "$W" commit -qam "rename and weaken"
check "a committed rename of an existing hook test is refused" "$(errors | grep -c 'old.test.sh: existing hook tests are frozen')" 1

exit $fail
