---
id: hypothesis-issue-tree
aliases: [hypothesis-issue-tree, issue-tree, structured-problem-solving]
name: "Hypothesis Issue Tree — Fuzzy Brief → MECE Tree → Analysis Plan"
category: strategy
description: Turns a fuzzy business problem into a checked problem statement, a MECE issue or hypothesis tree, and an analysis plan per leaf with a kill test, a stop rule against boiling the ocean, and a weekly hypothesis review. Use at the start of an engagement or any problem that needs structuring before analysis.
triggers: [issue tree, hypothesis tree, structure this problem, MECE, is this MECE, day one hypothesis, hypothesis-driven, problem statement, where do we start, workplan, analysis plan, boil the ocean, break down the problem, logic tree]
tags: [strategy, consulting, diagnosis-and-framing, problem-solving]
related: ["[[assumption-audit]]", "[[situation-assessment]]", "[[leverage-focus]]", "[[narrative-builder]]", "[[decision-memo]]", "[[engagement-kickoff]]"]
modules: [evidence-backed-answering]
status: active
version: 1
created: 2026-12-06
updated: 2026-12-06
# house-authored 2026-12-06. Method after Ethan M. Rasiel, The McKinsey Way (McGraw-Hill, 1999), read through the
# unlicensed distillation MichaelRochonnn/mckinsey-bcg-consulting @ 3ca573be6ae3b216c959cbb865c4eaf7d62fd0bb
# (skills structured-problem-solving-mckinsey, mckinsey-issue-tree-structuring, mece-compliance-validation,
# mckinsey-problem-solving-methodology, expert-interviewing-mckinsey). No text copied; checks and templates are ours.
---

# Hypothesis Issue Tree

**Contract**
- **Input:** a business problem or brief, often fuzzy or already self-diagnosed by the client, plus whatever context the user has.
- **Output:** the Problem Workplan below, inline; for an engagement, saved to `output/<YYYYMMDD>-<slug>-workplan.md` and kept current through the weekly review.
- **Allowed tools/artifacts:** conversation, user-supplied material, desk research for the day-one hypothesis (cite sources per Charter §2), expert interviews (`references/expert-interviews.md`).
- **Done when:** the problem statement names a decision owner, the decision and a date; the tree passes every MECE check in step 4; every leaf the team will work has an analysis row with data source, owner, due date and a kill result; leaves not worked are listed as "not doing"; the stop rule and the review date are written down.

**Triggers/Context**
- Start of an engagement, a diagnostic, a proposal's approach section, or any "where do we even start?" problem.
- A brief that names a solution instead of a problem ("we need a new CRM"), a vague goal ("improve margin"), or a causal claim nobody has checked.
- Not for grading evidence on an existing strategy (that is `assumption-audit`) or for the storyline of a finished answer (`narrative-builder`).

**Core Blueprint**
1. **Check the problem before solving it.** Write one sentence: who decides, what, by when, and how success is measured; name what is in and out of scope. Look for self-diagnosis: the brief prescribes a solution, the goal is vague, or a cause is asserted without data. Spend a short, bounded probe on it (a few questions, a quick look at the data, one or two people closer to the work). If the real problem differs, say so before the work starts: *"You asked us to look at X. The impact seems to sit in Y, because [fact]. We can do X as asked; we recommend Y."* The client chooses; record the choice.
2. **Choose the tree.** With a defensible answer after about a day of reading and two or three expert calls, build a **hypothesis tree**: the day-one answer stated as an action ("consolidate the three regional warehouses into one"), not a topic. Without one, build an **issue tree** of questions and form the hypothesis once facts arrive. A hypothesis is a theory to kill or keep, never the conclusion.
3. **Decompose with one rule per level.** Pick the rule that fits that level and keep it for all siblings:
   - *binary:* A / not-A (new vs existing customers);
   - *process:* the stages in order (acquire → onboard → serve → renew);
   - *components:* the parts of a whole (product lines, regions);
   - *formula:* the arithmetic of the outcome (profit = volume × (price − unit cost) − fixed cost). Prefer it when the outcome is a number: it makes the tree CE by construction.

   Aim for 2–5 top-level branches (3 reads best) and 3–7 children per node. Stop splitting when one analysis can answer the leaf.
4. **Run the MECE checks** and fix the tree, not the checklist:

   | Check | Question | Fix when it fails |
   |---|---|---|
   | ME: containment | Does any child contain or restate a sibling? | Move it under the sibling, or merge |
   | ME: level | Are siblings at the same level of abstraction (no goal next to a tactic)? | Push the lower-level item down a level |
   | ME: one rule | Do all siblings follow the same split rule? | Re-split the level with one rule |
   | ME: crossovers | Does an item touch two branches (e.g. a change that moves cost and quality)? | Split it by its main purpose and list each part once |
   | CE: sufficiency | If every child were answered, would the parent be answered? | Name the missing dimension and add it |
   | CE: "Other" | Is there an "Other" branch? | Allowed for 2–3 real outliers, never first, never large; more outliers mean the top-level rule is wrong: redesign |
5. **Write what must be true.** For each branch of the hypothesis, list the conditions that must hold for it to be right. Each condition becomes an analysis row: the question, the analysis, data and source, owner, due date, the **kill result** (the finding that would refute it), and whether it could change the decision. Grade evidence on load-bearing conditions with `assumption-audit`.
6. **Prioritise leaves.** Work only the rows that could change the decision; for a numeric outcome, rank them with `leverage-focus`'s driver logic. List the rest under "not doing" with one line each, so dropping them is a visible choice, not an omission.
7. **Set the stop rule before collecting.** For each worked row, write what "enough" looks like (a range, a sample size, a confidence level). Stop when the next fact would not change the decision, or when carrying the remaining uncertainty is cheaper than buying it. Business decisions need sufficient facts, not complete ones.
8. **Review the hypothesis weekly.** Two questions: what did we learn this week, and does it still fit the hypothesis? Mark rows killed or confirmed. When the facts contradict the hypothesis, change the hypothesis and log why; never bend the facts to fit the tree. Test the tree with 3–4 sharp people rather than alone; ask "what if the opposite were true?"
9. **Hand off.** The surviving answer goes to `narrative-builder` (storyline, elevator test) and `decision-memo`.

**Output Format**

```markdown
# Problem Workplan: <topic>

## Problem Statement
Decision owner · decision · by when · success measure · in scope / out of scope
Reframe: [none | "asked X, recommend Y because …" and the client's choice]

## Day-One Hypothesis
[One action sentence, or "issue tree, no hypothesis yet"]

## Tree
[Indented tree; the split rule named at each level]

## MECE Checks
| Check | Result | Fix made |
|---|---|---|

## Analysis Plan
| Leaf / condition | Analysis | Data and source | Owner | Due | Kill result | Changes decision? | Enough when |
|---|---|---|---|---|---|---|---|

## Not Doing
| Leaf | Why not |
|---|---|

## Review Log
| Date | Learned | Rows killed/confirmed | Hypothesis change |
|---|---|---|---|
```

**Optimizations/Gotchas**
- **A framework label is not analysis.** Naming "3C" or "MECE" proves nothing; each branch needs its own data.
- **Confirmation bias is the main risk of hypothesis-first work.** The kill result in every row and the weekly review exist to catch it; a row with no possible kill result is not a test.
- **Boiling the ocean looks like diligence.** A plan where every leaf is "high priority" has not been prioritised; the "not doing" list should rarely be empty.
- **"Other" as the first or largest branch** means the tree was built from the data at hand rather than from the problem.
- **Facts and hypotheses stay labelled** in every output (Charter §2): an unkilled hypothesis is still a hypothesis in the narrative.
