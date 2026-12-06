---
id: leverage-focus
aliases: [leverage-focus]
name: "Leverage Focus — Outcome → Binding Constraint → Next 90-Minute Block"
category: strategy
description: The principal's weekly operating loop for any arena (a career move, a pursuit, a business unit, a venture, the harness). Break the outcome into measured drivers, rank causes 80/20 with data, name the binding constraint (flows) or the cheapest lever (multiplicative trees) with a falsifiable test, set the target for the next protected 90-minute blocks, and review weekly what moved. One durable focus card per arena in output/focus/.
triggers: [80/20, pareto, what should I focus on, what is holding me back, binding constraint, bottleneck, where is the leverage, what moves the needle, focus card, 90-minute block, deep work block, weekly focus review, what moved this week, the one thing]
tags: [strategy, focus, constraints, pareto, driver-tree, prioritization, personal-operating-system, diagnosis-and-framing]
related: ["[[growth-barriers]]", "[[initiative-prioritizer]]", "[[portfolio-review]]", "[[harness-upgrade-scout]]"]
modules: [file-backed-state, evidence-backed-answering]
status: active
version: 1
created: 2026-12-05
updated: 2026-12-05
# House-authored 2026-12-05 from a verified reading of a "nine McKinsey rules" talk (NotebookLM notebook "McKinsey's Nine Rules for Strategic Business Growth"); verdicts in references/evidence.md.
---

# Leverage Focus — Outcome → Binding Constraint → Next 90-Minute Block

Most weeks fail on spread, not effort: equal attention across five drivers while one of them caps the result. This loop names that one driver with evidence, aims the principal's best hours at it, and checks every week whether it moved. It is for the principal's own arenas. A client's growth diagnosis goes to [[growth-barriers]]; a ranked project list goes to [[initiative-prioritizer]].

## Contract
- **Input:** one arena and its outcome as a number with a date ("a signed offer by a set date", "pursuit X signed by Q1", "harness: pending_over_14d < 10"). Whatever data exists for its drivers.
- **Output:** a focus card `output/focus/<arena-slug>.md` (one per arena, reopened and appended each week, never recreated), with the sections below. Summary inline.
- **Allowed tools/artifacts:** the vault and memory for the arena's history, `output/` ledgers (pipeline and pursuit trackers, run-forensics, CHANGE_LOG), web only for benchmarks. No calendar or vault writes: blocks are proposed, the principal books them.
- **Done when:** (1) every driver in the tree carries a current measured value or is marked *unmeasured*; (2) the card names its focus per step 4: for a flow, one constraint that passes both halves of the test; for a multiplicative tree, the chosen lever and why its gain is cheapest; for an additive one, the largest removable share from the Pareto; or, plainly, that the data cannot yet tell and which number to collect first; (3) the next blocks each have a written "moved when" target; (4) on a weekly pass, last week's targets are scored moved / not moved with the cause.

## Core Blueprint
1. **Outcome as a number and date.** Reject "grow sales" or "get a job". If the principal gives a direction, propose the number and confirm it.
2. **Driver tree, multiplicative where it is.** Break the outcome into its drivers (e.g. offers = target roles × applications × interview rate × offer rate; revenue = qualified opportunities × win rate × deal size × retention). Put the current measured value on every leaf.
   - Define each stage. A "close rate" on raw leads and a win rate on qualified opportunities are different numbers: a ~20% new-logo win rate is about average, not poor (Ebsta × Pavilion 2025).
   - Levers interact. More leads usually lowers the close rate, and a higher price usually lowers the win rate. Never multiply lever gains as if independent; state the expected knock-on per lever. A "3 × 1.7 × 2 = 10x" stack is a thinking tool, not a forecast.
3. **Pareto with data, not a feeling.** Rank causes (accounts, contacts, channels, failure codes, hours) by their contribution to the outcome and look at the cumulative curve. Drill one level deeper only while the curve still concentrates. Customer profit is often more skewed than 80/20: the top fifth can carry 150–300% of profit while the bottom fifth destroys it (reported for Kaplan & Narayanan 2001; secondary). 80/20 is a heuristic, not a law; if causes cannot be ranked with numbers, say "guess" and mark it.
4. **Find the focus — the test depends on the structure.**
   - **Flow or capacity** (stages in sequence, each feeding the next: a delivery pipeline, a review queue, the principal's own hours): the binding constraint is the stage where a gain moves the outcome *and* a gain anywhere else moves it by about nothing. Test both halves; the second is the one that discriminates. Then Goldratt's five focusing steps (The Goal, 1984): **identify → exploit** (get more from it without new spend) **→ subordinate** (everything else serves it, even at local cost) **→ elevate** (invest) **→ repeat**, because once relieved, the constraint moves.
   - **Multiplicative** (a × b × c, as in most step-2 trees): every factor has the same leverage — 20% on any one lifts the outcome 20% — so there is no single binding constraint, and pretending otherwise is theatre. Pick the lever whose 20% is cheapest and most credible: furthest below its benchmark, smallest knock-on on the others, soonest to show. Call it a choice, not a constraint.
   - **Additive** (a + b + c: failure counts by cause, cost lines, hours by activity): no constraint either; step 3's Pareto picks the target — the largest share you can actually remove. (Found on the first trial, 2026-12-05: harness failures are a sum of failure codes.)
   - Either way, name it specifically ("no warm intro path to the three people who decide", not "networking"). The constraint method's evidence is strongest in manufacturing flows (Mabin & Balderstone 2003, >80 published cases, likely publication bias); in sales and careers the limit can be demand, or two things at once — say so rather than force one.
5. **Aim the protected blocks.** The principal's first protected block of the day goes to the constraint, with email, chat and meetings closed. Before each block, write what will have *moved when* it ends (an artefact sent, a number changed, a decision made). Propose the slots; never book them. The evidence supports an *uninterrupted* block, not 90 minutes as such: 90 is a starting value. For the first week, log each block's start, first interruption and natural break, and set the length from where the breaks cluster (see `references/evidence.md`).
6. **Weekly pass (same card, appended).** Score each target moved / not moved with the cause. Re-run step 4: if the constraint moved (or the chosen lever's cheap gain is used up), say where to, and restart there. If the same target missed twice, the next block shrinks the target, not the ambition.
7. **Decide in the 40–70 range — the principal, not the agent.** When the next move is a bet, state roughly how complete the information is, name the missing piece that would change the choice, say whether the move is reversible, and recommend a call. The rule ("P = 40 to 70 … once the information is in the 40 to 70 range, go with your gut") is attributed to Colin Powell by Oren Harari's 1996 leadership primer; it is not traced to Powell's own writing, and there P is the probability of success. It applies to the principal's decisions. It never licenses the agent to state a guess as a fact: unknowns stay labelled as unknowns.

## Output — the focus card
```markdown
# Focus — <arena> · outcome: <number> by <date>

## Driver tree (measured <date>)
| Driver | Current | Source | Knock-on if pushed |
|---|---|---|---|

## Pareto (top of the curve)
| Cause | Share of outcome | Cumulative |
|---|---|---|

## Binding constraint
<one line> · structure: flow / multiplicative / additive · test: <gain here → outcome; gain elsewhere → outcome> or <why this lever's gain is cheapest> · step: identify / exploit / subordinate / elevate

## Next blocks
| Block (proposed slot) | Moved when | Result (weekly pass) |
|---|---|---|

## Weekly log
### <YYYY-MM-DD> — moved / not moved; constraint now: <same / moved to …>
```

## Optimizations/Gotchas
- **Quote only verified figures.** Several numbers that circulate with these rules are wrong or unsourced ("5% of roles create 95% of value", "9x more productive", "move 1% of budget", "50% more value"). Use the verified forms and the never-quote list in `references/evidence.md`.
- **A story is not the evidence.** The source talk's proof case for recursive 80/20 (a restaurant chain built on flavour) later went through a CVA and administration. Focus on the outcome driver; it does not cover financing, cost or unit economics unless they are in the tree.
- **Harness as an arena.** For the harness, the outcome is a forensics or verdict-sweep number, and the Pareto runs over failure codes. Proposals that relieve the named constraint come first.
- **Sleep and energy are not tracked here.** The talk's "manage your energy like an athlete" rule has no consumer in this harness; it is noted in the evidence file and left to the principal.
