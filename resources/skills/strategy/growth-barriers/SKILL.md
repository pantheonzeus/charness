---
id: growth-barriers
aliases: [growth-barriers]
name: "Growth Barriers"
category: strategy
description: Identifies the true constraint blocking growth and separates root causes from symptoms. Use for stalled growth, revenue plateau, funnel issues, retention problems, sales productivity, market expansion blockers, or "why are we not growing?" questions.
triggers: [stalled growth, revenue plateau, funnel issues, retention problems, sales productivity, market expansion blockers, why are we not growing]
tags: [strategy, consulting, diagnosis-and-framing]
related: ["[[situation-assessment]]", "[[assumption-audit]]"]
modules: [evidence-backed-answering]
status: active
version: 2
created: 2026-07-26
updated: 2026-12-05
# imported verbatim (body unchanged except the dated "House additions" section appended 2026-12-05) from aapersh/strategy-skills-for-claude, skills/01-diagnosis-and-framing/growth-barriers.md — original frontmatter used name: "growth-barriers" (slug-as-name convention); description preserved above.
---

# Growth Barriers

## Contract
- **Input:** a growth target/gap and whatever funnel, retention, or sales-productivity data the user can supply.
- **Output:** the Growth Barrier Diagnosis structure below, delivered inline; save to `output/` and index into the vault for a standing engagement (Charter §4).
- **Allowed tools/artifacts:** conversation plus user-supplied data.
- **Done when:** the Binding Constraint names one or two causes (never a long list), every Barrier Assessment row carries real evidence and a confidence level, and each Recommended Action traces directly to the diagnosed constraint.

## When To Use

Use this skill when growth is underperforming and leadership is debating symptoms. It helps identify the binding constraint across demand, conversion, retention, monetization, capacity, product, and execution.

## Strategy-Consulting Approach

Build a growth driver tree, quantify where momentum breaks, and isolate the constraint that matters most. Treat growth as a system, not a list of initiatives.

## Workflow

1. Define the growth target, baseline, and gap.
2. Build a driver tree for growth.
3. Gather signals across acquisition, activation, conversion, retention, expansion, pricing, and capacity.
4. Identify where the funnel or system breaks.
5. Distinguish symptoms from root causes.
6. Recommend the highest-leverage tests or actions.

## Output Format

```markdown
# Growth Barrier Diagnosis

## Growth Gap
[Target, current trajectory, size of gap.]

## Driver Tree
[MECE breakdown of growth drivers.]

## Barrier Assessment
| Driver | Evidence | Impact | Confidence | Root Cause |
|---|---|---|---|---|

## Binding Constraint
[The constraint most limiting growth.]

## Recommended Actions
1. [Action]
2. [Action]
3. [Action]
```

## Quality Bar

- Start from the growth equation.
- Identify one or two binding constraints, not a long issue list.
- Use evidence to separate cause from symptom.
- Link every action to the diagnosed constraint.

## House additions (2026-12-05) — make the constraint falsifiable
Verdicts and sources: `strategy/leverage-focus/references/evidence.md`.
- **Test the constraint by structure.** In a flow (stages in sequence, capacity-limited), a driver is binding only if a gain there moves the outcome *and* a gain elsewhere moves it by about nothing; test both halves. In a multiplicative growth equation (traffic × conversion × price × retention) every factor has equal leverage, so no factor is binding by arithmetic: name the one whose gain is cheapest and most credible, and say it is a choice. Write the test next to the Binding Constraint.
- **Then Goldratt's five focusing steps** (The Goal, 1984): identify → exploit (more from it, no new spend) → subordinate everything else to it → elevate (invest) → repeat, because the constraint moves once relieved. The evidence base is mostly manufacturing and published successes (Mabin & Balderstone 2003); in demand-limited businesses say when the constraint is demand, or two things at once.
- **Define funnel stages before benchmarking.** A close rate on raw leads and a win rate on qualified opportunities differ; an average new-logo win rate is about 19–21% (Ebsta × Pavilion 2025; Bridge Group), so ~20% is not "poor".
- **Levers interact.** More leads tends to lower the close rate; a higher price tends to lower the win rate. Show the knock-on per lever; never multiply lever gains as if independent.
- **Pricing as a lever.** On an average S&P 1500 income statement, a 1% price rise at stable volume lifts operating profit by about 8%, roughly three times the effect of 1% more volume (Marn, Roegner, Zawada, McKinsey 2003). It is a large-company average, not evidence that any given firm undercharges.
