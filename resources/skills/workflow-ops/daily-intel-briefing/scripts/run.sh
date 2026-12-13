#!/usr/bin/env bash
# Entrypoint for the daily-intel-briefing skill — launchd (com.cbrain.daily-intel-briefing,
# Sun-Thu 17:30, so tomorrow's podcasts are ready before breakfast) calls this; so did the console's Run now
# until the console was disabled (2026-12-13).
# Resolves its own path, sets PATH, and drives one headless `claude -p` run through
# scripts/run_agent.sh, so every run lands in output/.runs/_ledger/daily-intel.jsonl.
# Then podcast.sh (the two-host Kokoro episode) and wrapup.py offer (the day's topics as the Reminders list
# "Go deeper"). The NotebookLM episodes come later, from com.cbrain.daily-intel-wrapup (wrapup.py collect).
#
# Dry run (prints the resolved command, launches nothing):  ./run.sh --dry-run
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# scripts/ -> daily-intel-briefing/ -> workflow-ops/ -> skills/ -> resources/ -> repo root
REPO_ROOT="$(cd "$SCRIPT_DIR/../../../../.." && pwd)"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
# Subscription, not API: never let a stray key redirect billing.
unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN

DAY="$(date +%Y-%m-%d)"
SPINE="$REPO_ROOT/output/.runs/$(date +%Y%m%d)-daily-intel/RESPONSE.md"
PROMPT="Read and follow resources/skills/workflow-ops/daily-intel-briefing/SKILL.md (a repo skill: open it with Read, not the Skill tool) end-to-end for $DAY. Write output/briefings/$DAY.json and its deep-dive pages, make scripts/briefing.py check print OK, and tick every checkpoint in output/.runs/$(date +%Y%m%d)-daily-intel/RESPONSE.md before stopping."
HELPER="resources/skills/workflow-ops/daily-intel-briefing/scripts/briefing.py"
PAGE="resources/skills/workflow-ops/reading-pages/scripts/page.py"
TOOLS=(Glob Grep WebSearch WebFetch "Bash(python3 $HELPER:*)" "Bash(python3 $REPO_ROOT/$HELPER:*)" "Bash(uv run $PAGE check:*)")

if [[ "${1:-}" == "--dry-run" ]]; then
  echo "repo root : $REPO_ROOT"
  echo "would run : scripts/run_agent.sh daily-intel $SPINE \"$PROMPT\" --permission-mode acceptEdits --allowedTools ${TOOLS[*]}"
  exit 0
fi

cd "$REPO_ROOT"
mkdir -p output/briefings
echo "[$(date '+%F %T')] daily-intel-briefing start ($DAY)"
bash "$REPO_ROOT/scripts/run_agent.sh" daily-intel "$SPINE" "$PROMPT" \
  --permission-mode acceptEdits --allowedTools "${TOOLS[@]}"
# The podcast follows the briefing. Its failure never fails the briefing run.
# The reading page (reading-pages skill) from the JSON: mechanical, no agent. podcast.sh refreshes it with the episode.
[[ -f "output/briefings/$DAY.json" ]] && { python3 "$SCRIPT_DIR/briefing.py" page "$DAY" || echo "[$(date '+%F %T')] briefing page failed (briefing itself is fine)"; }
# The evening pick: topics to Reminders now, episodes only for the picked ones at the wrap-up run.
[[ -f "output/briefings/$DAY.json" ]] && { python3 "$SCRIPT_DIR/wrapup.py" offer "$DAY" || echo "[$(date '+%F %T')] wrap-up offer failed (briefing itself is fine)"; }
bash "$SCRIPT_DIR/podcast.sh" "$DAY" || echo "[$(date '+%F %T')] briefing-podcast failed (briefing itself is fine)"
[[ -f "output/briefings/$DAY.json" ]] && python3 "$SCRIPT_DIR/briefing.py" page "$DAY" || true
# Finished past the 21:30 wrap-up slot (the Mac slept): collect now, or tonight's offer is never collected.
NOW=$((10#$(date +%H%M)))
if [[ -f "output/briefings/$DAY/wrapup.json" ]] && { [[ $NOW -gt 2130 ]] || [[ $NOW -lt 1200 ]]; }; then
  python3 "$SCRIPT_DIR/wrapup.py" collect latest || echo "[$(date '+%F %T')] late wrap-up collect failed"
fi
