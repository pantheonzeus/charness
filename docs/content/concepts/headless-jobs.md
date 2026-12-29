# Headless jobs

The scheduled agents (briefings, mail triage, meeting prep, research loops) run without anyone watching. Every one of the {{ jobs_count }} jobs goes through the same runner, under the same rules.

## One agent file per job

Each job is defined once in [`.claude/agents/<job>.md`](gh:.claude/agents/):

```yaml
---
name: vault-frontier
description: Scheduled weekday vault-expansion agent…
model: claude-sonnet-5-5   # pinned; changes only after the regression suite passes on the candidate
effort: high
budget_usd: 3              # hard cap per run
untrusted_ingest: true     # its input is outside text: every vault note it writes gets labelled
write_scopes:              # hook-enforced: Write/Edit only inside these
  - "output/frontier/????-??-??.json"
  - "cbrain/projects/*.md"
  - "output/.runs/????????-vault-frontier/*"
---
You are the scheduled vault-frontier agent. …
```

The body says what the job owns, what it writes, what it never touches, and what success looks like.

## Domain agents

{{ domains_count }} more agent files are domain agents: research, knowledge, sales, strategy, content, technology and design. Each declares the skill categories it covers:

```yaml
---
name: sales
categories: [sales]        # its skill registry lists these only; the rest are named, not listed
model: claude-opus-5-5
effort: medium
budget_usd: 3              # cap for a headless run
write_scopes:              # hook-enforced, headless and as a chat subagent alike
  - "output/[!.]*"
  - "output/.runs/[!_]*"
  - "cbrain/Clients/*"
---
**Domain: Sales** …
```

A domain agent runs in two ways. In a session, the main agent hands it a task packet with the Agent tool. A `SubagentStart` hook gives it its own categories' skills, and the write guard reads the subagent's type from the hook input and holds it to its scopes. Headless, the runner or the console runs it like a job (`agent: sales` in a console task).

A job can `extends: <domain>`. It then takes the domain's model, effort and categories when it doesn't set them itself, and the domain's rules are appended to its prompt. The safety keys are never inherited: write scopes, budget, sandbox, code mode and the untrusted-ingest flag stay explicit in each job's own file. Delegation is one level deep, enforced by the [nesting guard](../governance/guardrails.md#nesting-guard), and a domain never extends another.

## One runner for every job

[`scripts/run_agent.sh`](gh:scripts/run_agent.sh) wraps a single `claude -p` call, so every job is measured the same way:

1. Applies the agent file, with `extends:` resolved: model, effort and `--max-budget-usd`. It appends one prompt file: the shared headless rules ([`resources/agents/headless.md`](gh:resources/agents/headless.md), their only copy), then the domain's rules.
2. Appends the model family's prompt addendum from [`resources/models/`](gh:resources/models/README.md). These are Anthropic's tested fixes for that model, copied word for word.
3. Exports `CBRAIN_JOB`, so the write guard holds the run to its `write_scopes`.
4. Snapshots the vault before and after, into the private vault history.
5. Reopens the job's handoff `RESPONSE.md`. The file is the record, not the reply.
6. Appends cost, turns, duration and outcome to `output/.runs/_ledger/<job>.jsonl`, and classifies the run as clean, degraded or failed, with a failure code read from the transcript.

A circuit breaker stops all jobs after three API-pressure failures. `scripts/agent_scorecard.sh` summarizes the ledger per job: success rate, yield, cost per productive run.

## Scheduling

Jobs run as `com.cbrain.*` launchd agents. Each loop ships a reference plist in its skill's `schema/` folder. Replace the placeholder home-directory paths with your own and load it with `launchctl`. Loops tied to an employer's systems are declared in its pack and loaded together: `python3 scripts/employer.py loops --load --apply`.

Most loops are split into a cheap trigger and a costly agent. A deterministic poll runs often and costs nothing; the agent wakes only when there is something new.

## Getting the output to you

A laptop sleeps when you are away from it, and a job that runs then finishes late. So the jobs that feed your morning run the evening before, while the machine is awake, and hand the result to something that delivers on its own clock:

- **Apple Reminders.** The daily briefing offers its topics as a Reminders list with an evening alert; you tick up to four on your phone. The wrap-up run makes the episodes for those and creates one reminder that alerts at 07:00 the next workday through iCloud. The audio goes to iCloud Drive, so it plays offline. ([`wrapup.py`](gh:resources/skills/workflow-ops/daily-intel-briefing/scripts/wrapup.py))
- **Work items as counts.** Only public titles leave the machine, each through `scripts/outbound_gate.py`. Meeting preps, open mail and upgrade proposals appear as numbers, with a neutral link into the vault.
- **Your own Messages thread.** A voice message or a `Todo:` text to yourself becomes a work-queue task: transcribed on the Mac, triaged with up to three questions sent back by iMessage, worked in a weekday slot, delivered as a PDF to your mail. An `Ask:` text gets a full-context answer the same way. One watcher binary reads the thread and only queues commands; launchd jobs do the work. ([`work-queue`](gh:resources/skills/workflow-ops/work-queue/SKILL.md), [`phone-ask`](gh:resources/skills/workflow-ops/phone-ask/SKILL.md))
- **Decisions in a session.** Anything that waits for your call can be answered from a Claude Code session: `webapp/tasks.py answer <task-id> "Go"` for staged tasks, `triage.py open` / `decide` for mail. The console is optional.

## Standing goals

The feeds bring material in; what matters is yours to say. A voice message that starts with "Goal" (or a `Todo: Goal: …` text) becomes a goal ticket. At any hour, a short coach run reads it back: end state, purpose, what the feeds should bring, what you expect to hear, guardrails, review date, and the parts you left out. It restates your words and adds no positions. You confirm with `ok T12`, typed or spoken, and the goal is stored as `G1`, `G2` … in `output/goals/`. `work_queue.py tie <feed> G1` records which goals a feed serves, and `work_queue.py goals check` lists the feeds that ran in the last two weeks and serve none.

## Code-mode and sandboxing

Bash-run writes never pass the write hook, so they get the vault by one of two paths only:

- **`scripts/vault_api.py`**, a typed, all-or-nothing batch writer that enforces the same scopes and provenance rules in its own code, and locks each note so concurrent jobs never drop each other's appends;
- **none at all.** A job whose agent file says `code_mode: true` (it runs code it wrote) is sandboxed at OS level, with the vault and the harness denied for writing.

## Failure forensics

`workflow-ops/run-forensics` classifies each failed or degraded run against a closed taxonomy, opens an issue when a failure code recurs, and closes the loop with a human-approved fix. The fix is verified over a window scaled to the code's pre-fix rate. [Evaluation →](../governance/evaluation.md)

## Health and use

A job that runs is not yet a job that helps. [`scripts/health_check.py`](gh:scripts/health_check.py) runs nightly, confirms each job ran and its result arrived, and sends one reminder to your phone when not. [`scripts/usage_meter.py`](gh:scripts/usage_meter.py) sets each job's runs and cost against your recorded use (an answer on the phone, a ticked or played episode, a decision, the job named in a session), and Sunday's 07:00 reminder names the jobs nobody used in 14 days. A run with no use signal is not proof of no use, so the reminder leaves the call to you.

[Add your own job →](../guides/add-a-headless-job.md)
