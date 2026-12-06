#!/usr/bin/env bash
# Regression test for the three 2026-11-29 checkers: evidence_lint --deliverable, contradicts_lint, scripts/policy.py.
# Hermetic: fixtures in a temp dir; policy.py runs the real hooks against its own mirror repo.
# Run: bash .claude/hooks/tests/harness-checkers.test.sh   (exit 0 = all pass)
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
fail=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1 (got $2, want $3)"; fail=1; fi; }

# 1. Numbers checker: a metric backed only by a search check fails; a read-at-source one passes; no flag = old behaviour.
cat > "$T/ev.md" <<'X'
| Claim | Type | Source | Check |
|---|---|---|---|
| AlphaProof 58.3% formal IMO | observed | search summary | parent-verified |
| AlphaGeometry 2 84% | observed | arXiv abstract | read at source |
X
printf '```metrics\n[{"label": "a", "value": "58.3%%"}]\n```\n' > "$T/bad.md"
printf '```metrics\n[{"label": "b", "value": "84%%"}]\n```\n' > "$T/good.md"
python3 "$REPO/resources/skills/_shared/scripts/evidence_lint.py" "$T/ev.md" --deliverable "$T/bad.md" >/dev/null; check "metrics: parent-verified only fails" $? 1
python3 "$REPO/resources/skills/_shared/scripts/evidence_lint.py" "$T/ev.md" --deliverable "$T/good.md" >/dev/null; check "metrics: read at source passes" $? 0
printf '| AlphaGeometry 2 84%% table | observed | login wall | not confirmed |\n' >> "$T/ev.md"
python3 "$REPO/resources/skills/_shared/scripts/evidence_lint.py" "$T/ev.md" --deliverable "$T/good.md" >/dev/null; check "metrics: not-confirmed row wins" $? 1
python3 "$REPO/resources/skills/_shared/scripts/evidence_lint.py" "$T/ev.md" >/dev/null; check "metrics: no flag, no metrics check" $? 0
printf '```metrics\n{"items": [{"label": "c", "value": "999"}], "confidence": "high"}\n```\n' > "$T/wrapped.md"
python3 "$REPO/resources/skills/_shared/scripts/evidence_lint.py" "$T/ev.md" --deliverable "$T/wrapped.md" >/dev/null; check "metrics: {items: [...]} form is checked" $? 1
printf '| Claim | Type | Source | Check |\n|---|---|---|---|\n| Revenue grew 84.5%% | observed | annual report | read at source |\n' > "$T/ev2.md"
python3 "$REPO/resources/skills/_shared/scripts/evidence_lint.py" "$T/ev2.md" --deliverable "$T/good.md" >/dev/null; check "metrics: 84 is not backed by 84.5" $? 1

# 2. Contradicts lint: not-found wording fails even with a link; no link fails; a source after the callout passes.
C="$REPO/resources/skills/vault-hygiene/vault-maintenance/scripts/contradicts_lint.py"
printf -- '- **Scores could not be found and are withdrawn.** — [x](https://arxiv.org/abs/1)\n  > [!warning] Contradicts "90" above.\n' > "$T/nf.md"
printf -- '- **A finding.** No link here.\n  > [!warning] Contradicts "x" above.\n' > "$T/ns.md"
printf -- '- **Brent rose 13%%.**\n  > [!warning] Contradicts "the $60s" above.\n  — [IEA](https://www.iea.org/r)\n' > "$T/ok.md"
python3 "$C" "$T/nf.md" >/dev/null; check "contradicts: not-found with link fails" $? 1
python3 "$C" "$T/ns.md" >/dev/null; check "contradicts: no source fails" $? 1
python3 "$C" "$T/ok.md" >/dev/null; check "contradicts: source after callout passes" $? 0
printf -- '- **The paper was withdrawn by its authors.** — [arXiv notice](https://arxiv.org/abs/2)\n  > [!warning] Contradicts "the 2x gain" above.\n' > "$T/wd.md"
python3 "$C" "$T/wd.md" >/dev/null; check "contradicts: a sourced withdrawal passes" $? 0

# 3. Policy tool: canary passes, known decisions hold, nothing is logged to the real forensics file.
LOG="$REPO/output/.runs/_forensics/hooks.jsonl"; before=$(wc -l < "$LOG" 2>/dev/null || echo 0)
python3 "$REPO/scripts/policy.py" can-write main "$HOME/.zshrc" | grep -q '^DENY'; check "policy: main outside zones denied" $? 0
python3 "$REPO/scripts/policy.py" can-write agent:general-purpose cbrain/projects/X.md | grep -q '^DENY'; check "policy: unscoped subagent denied on vault" $? 0
python3 "$REPO/scripts/policy.py" can-write main output/x.md | grep -q '^ALLOW'; check "policy: main allowed in output" $? 0
python3 "$REPO/scripts/policy.py" can-write main "$REPO/../case-study/x.md" | grep -q '^ALLOW'; check "policy: sibling case-study allowed, as the hook does" $? 0
python3 "$REPO/scripts/policy.py" can-fetch "https://example.com/?q=a@example.org" | grep -q '^DENY'; check "policy: email in URL denied" $? 0
python3 "$REPO/scripts/policy.py" can-write job:no-such-job cbrain/projects/X.md >/dev/null 2>&1; check "policy: unknown job refused, not ALLOW" $? 1
after=$(wc -l < "$LOG" 2>/dev/null || echo 0); check "policy: real forensics log untouched" "$after" "$before"
exit $fail
