---
id: narrative-builder
aliases: [narrative-builder]
name: "Narrative Builder"
category: strategy
description: "Builds executive strategy narratives using Pyramid Principle, SCQA, answer-first communication, and hostile-question prep. Use for strategy story, board deck storyline, executive narrative, recommendation story, presentation structure, or \"make this land\" requests. Not for pitch visuals, slide design, proposal reviews, or a talk track for an existing deck."
triggers: [strategy story, board deck storyline, executive narrative, recommendation story, presentation structure, make this land]
tags: [strategy, consulting, alignment-and-executive-communication]
related: ["[[decision-memo]]", "[[stakeholder-alignment]]", "[[communication-architecture]]"]
status: active
version: 3
created: 2026-07-26
updated: 2026-12-06
# imported verbatim (body unchanged except the dated "House additions" section appended 2026-12-06) from aapersh/strategy-skills-for-claude, skills/06-alignment-and-executive-communication/narrative-builder.md — original frontmatter used name: "narrative-builder" (slug-as-name convention); description preserved above.
# Note: overlaps in theme with content/communication-architecture (Executive TL;DR -> Strategic Narrative) — that skill formats messages/reports in the Soul.md voice; this one builds the story structure (Pyramid/SCQA) for a strategy recommendation specifically.
---

# Narrative Builder

## Contract
- **Input:** an already-formed recommendation that needs to land with a specific audience.
- **Output:** the Executive Narrative structure below, delivered inline; feeds into `[[decision-memo]]` or a slide deck as the storyline backbone.
- **Allowed tools/artifacts:** conversation only — this skill structures an existing recommendation, it does not originate new analysis or evidence.
- **Done when:** the Core Message is one sentence, every Storyline headline could stand alone as the takeaway, and the Hostile Questions table has a real answer for each entry, not a placeholder.

## When To Use

Use this skill when the recommendation is mostly known but the story needs to land quickly with executives, boards, investors, or leadership teams.

## Strategy-Consulting Approach

Lead with the answer, structure support in a pyramid, and anticipate the questions a skeptical executive will ask. Use SCQA when the audience needs context and urgency.

## Workflow

1. Clarify audience, decision, tone, and desired action.
2. Extract the core recommendation and supporting logic.
3. Choose the story pattern: pyramid, SCQA, options, transformation, or roadmap.
4. Build a headline sequence.
5. Prepare hostile questions and answers.
6. Produce an executive-ready narrative outline.

## Output Format

```markdown
# Executive Narrative

## Audience and Decision
[Who must decide and what they must do.]

## Core Message
[One sentence.]

## Storyline
| Page or Section | Headline | Purpose |
|---|---|---|

## Pyramid Logic
[Recommendation, supporting arguments, evidence.]

## Hostile Questions
| Question | Answer |
|---|---|
```

## Quality Bar

- The first minute should reveal the recommendation.
- Headlines should tell the story by themselves.
- Include likely objections.
- Remove setup language that does not help the decision.

## House additions (2026-12-06) — elevator test, content freeze, no bluffing
Method after Ethan M. Rasiel, *The McKinsey Way* (1999), read through MichaelRochonnn/mckinsey-bcg-consulting @ 3ca573b; wording ours.
- **Elevator test before the storyline is final.** Say the recommendation in 30 seconds: the problem as the audience framed it, the action, the benefit as a number with a timeframe ("cuts order-to-cash by 9 days within two quarters"), and at most the three strongest supports. If it does not fit, the Core Message is not one sentence yet.
- **Freeze content 24 hours before a high-stakes presentation.** After the freeze, only fix errors; spend the time on a timed rehearsal and on the Hostile Questions table. Agree the freeze with the sponsor up front so a late "small change" from the top is declined politely, not absorbed overnight.
- **Never bluff a hostile question.** "I don't know; we'll come back by Thursday with the number" beats an invented answer; log the open question and close it. A guessed answer stated as fact breaks Charter §2.
