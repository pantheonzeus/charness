#!/usr/bin/env bash
# One entry point for every repo check. CI (.github/workflows/ci.yml) runs exactly this, so a green
# local run means a green CI run. Exits non-zero if any check fails; runs them all before exiting.
#
#   hook tests   .claude/hooks/tests/*.test.sh (each exits non-zero on a failed case)
#   skills       frontmatter lint + Agent Skills spec export (errors block, warnings don't)
#   agents       every .claude/agents/<job>.md is a complete registry entry (scripts/agent_registry.py)
#   change log   every CHANGE_LOG.md entry since 2026-12-25 names the test that proves it
#   vault slice  the shareable-slice rules for cbrain-bridge on a synthetic vault (scripts/vault_slice.py)
#   qm skills    the work-skill selection and export gate for the team's qm (scripts/qm_skills.py)
#   phone        the Reminders decision sync, the phone capture inbox, the podcast play commands, the Ask: queue and the work queue, on fakes
#   health       the nightly health check and the usage meter, on fake jobs, ledgers and sessions
#   memory       the memory sweep's enforcement flags; the LinkedIn veto on AI-authorship admissions
#   python       ruff, rules and exceptions in ruff.toml
#   shell        shellcheck, error severity
#
# Needs python3, jq and uv (ruff, shellcheck and the lints' PyYAML come pinned through uv).
# Usage: scripts/check.sh
set -uo pipefail
cd "$(dirname "$0")/.."

RUFF=ruff@0.17.4
PYYAML=pyyaml==6.0.2   # the skill lints import yaml; a clean runner has none
MARKDOWN=markdown==3.11.4   # phone-ask's renderer
SHELLCHECK=shellcheck-py==0.11.0.1
failed=()

run() {   # run <label> <command...>
  local label=$1; shift
  printf '== %s\n' "$label"
  if "$@"; then printf -- '-- ok: %s\n\n' "$label"; else printf -- '-- FAILED: %s\n\n' "$label"; failed+=("$label"); fi
}

for t in .claude/hooks/tests/*.test.sh; do run "$(basename "$t" .test.sh)" bash "$t"; done
run "skill frontmatter" uv run -q --no-project --with $PYYAML python3 resources/skills/vault-hygiene/skill-library-maintenance/scripts/lint_frontmatter.py
run "agent registry" python3 scripts/agent_registry.py check
run "change log" bash -c "python3 resources/skills/_shared/scripts/change_log_check.py selftest && python3 resources/skills/_shared/scripts/change_log_check.py check"
run "vault slice" python3 scripts/vault_slice.py selftest
run "qm skills" python3 scripts/qm_skills.py selftest
run "phone decisions" python3 scripts/phone_decisions.py selftest
run "phone capture" python3 resources/skills/workflow-ops/phone-capture/scripts/capture.py selftest
run "phone play" python3 scripts/phone_play.py selftest
run "work queue" python3 resources/skills/workflow-ops/work-queue/scripts/work_queue.py selftest
run "phone ask" uv run -q --no-project --with $MARKDOWN python3 resources/skills/workflow-ops/phone-ask/scripts/phone_ask.py selftest
run "health check" python3 scripts/health_check.py selftest
run "usage meter" python3 scripts/usage_meter.py selftest
run "memory sweep" python3 scripts/memory_sweep.py --selftest
run "linkedin veto" python3 resources/skills/workflow-ops/linkedin-viral-scheduler/scripts/test_ai_authorship_veto.py
run "blog watch" python3 resources/skills/research/blog-watch/scripts/blog_watch.py selftest
run "skill spec export" uv run -q --no-project --with $PYYAML python3 resources/skills/vault-hygiene/skill-library-maintenance/scripts/spec_export.py check
run "ruff" bash -c "git ls-files -z '*.py' | xargs -0 uvx $RUFF check --quiet"
run "shellcheck" bash -c "git ls-files -z '*.sh' 'scripts/git-hooks/*' | xargs -0 uvx --from $SHELLCHECK shellcheck -S error"

if [ ${#failed[@]} -gt 0 ]; then
  printf 'check: %d failed: %s\n' "${#failed[@]}" "${failed[*]}"
  exit 1
fi
echo "check: all passed"
