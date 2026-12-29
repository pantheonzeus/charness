---
id: academic-paper-style
aliases: [academic-paper-style]
name: "Academic Paper Style — write papers like a strong conference paper, on top of plain English"
category: content
description: Writes and revises academic papers (journal or conference manuscripts, sections, abstracts) in the register of four principal-chosen exemplars (ICLR, NeurIPS, arXiv ML papers); rhetorical moves per section, "we" as authors, long qualified sentences, calibrated claims tied to evidence, fair positioning against prior work. Runs as an academic layer over plain-english, which keeps every rule this skill does not override.
triggers: [academic paper, journal paper, research paper, scientific paper, manuscript, write the paper, paper draft, paper introduction, related work section, academic writing, scientific writing, academic style, paper style, write like a paper, revise the manuscript]
tags: [writing, english, style, academic, papers, manuscripts]
related: ["[[plain-english]]", "[[speaker-submission]]", "[[deep-research]]", "[[source-distillation-topic-note]]"]
status: active
version: 2
created: 2026-12-13
updated: 2026-12-13
references: [references/style-profile.md]
scripts: [../klartext-deutsch/scripts/text_check.py]
---

# Academic Paper Style

**Contract**
- **Input:** a paper to write or revise: a full manuscript, one section, an abstract, or notes to turn into paper prose. Plus the target venue, if known.
- **Output:** the text as a new version in `output/<YYYYMMDD>-<slug>-vN/` (never overwritten), and one check line: `text_check.py --lang en` hits before and after, the hits kept and why, and the sentence-length median (counted by hand on the revised sections; the script prints none).
- **Allowed tools/artifacts:** read, write, `resources/skills/content/klartext-deutsch/scripts/text_check.py`, [references/style-profile.md](references/style-profile.md).
- **Done when:** each section follows its moves (rules 8 to 13), every claim carries a citation or a pointer to its own evidence, the plain-english rules this skill keeps are clean, and numbers match the source.

**Triggers/Context**
- Any text that goes to reviewers, a journal or a conference as a paper: manuscript, extended abstract, section rewrite, camera-ready revision.
- **How the two skills split the work.** This skill sets the register and the structure. [[plain-english]] then runs as the language pass with the overrides in the table below; every plain-english rule the table does not name stays in force.
- Not for: talk abstracts and CFP pitches ([[speaker-submission]]), reviewer response letters (borrow rules 14 to 18), grant proposals, posts about a paper.
- **Venue rules win.** Author guidelines (structured abstract, word limit, reference style, headings, "I" for single authors, anonymity) override anything here. Read them first and note them in the run.
- **Where the style comes from.** Four empirical ML papers the principal chose on 2026-12-13, measured and quoted in [references/style-profile.md](references/style-profile.md). For conceptual or management papers, keep the register and adapt the moves as rule 9a says: experiments become propositions, cases or a research design. Rule 12 holds either way.

**Overrides of plain-english** (rule numbers are plain-english's)

| plain-english | in a paper |
|---|---|
| 1 Tone: a partner in a client meeting | A researcher explaining to a peer in the field: precise, unhurried, explicit about assumptions. No selling. |
| 2 Address "you", "we" = the team | "We" means the authors, also in method and results ("we find", "we observe"). The reader is never "you". Imperatives that guide the reader are fine ("Consider", "Note that", "Recall from Section 2"). |
| 3 Rhythm: 8 to 22 words | Median 21 to 31 words in the sources. Aim for a median of 20 to 28; long sentences are fine when they carry one idea with its qualifiers. Fewer than 1 sentence in 10 under 10 words, and only for a thesis ("Structure matters."). |
| 6 Contrast frames: at most one per page | Positioning against prior work is the point of related work: "In contrast", "Unlike", "whereas", "rather than" are allowed there and in method choices. Rhetorical "It's not X, it's Y" stays banned. |
| 8 AI vocabulary | Defined technical terms stay: "robust to X" (a measured property), "loss landscape". The verbs stay banned (principal, 2026-12-13): write "use", "exploit", "build on" instead of "leverage", "harness", "unlock" (the sources use "leverage" under 1 per 1,000 words; see Gotchas). |
| 10 Typography: bold only for list leads | Bold run-in paragraph headings are allowed ("Dataset.", "Results.", "Modularity."). Dashes stay at most once per page; the sources use 0 to 0.7 per 1,000 words. |
| 11 to 13 Headlines state a benefit | Section headings are conventional labels (Introduction, Related Work, Method, Experiments, Conclusion) or a short noun phrase. The title is a noun phrase naming the contribution ("Spatially Structured Recurrent Modules"), with no claim. Rule 12 stays stricter: no title, abstract or heading promises more than the results show. |

| 14 Structure stays exact | Section order, claims, citations and numbers stay. Sentences may move within a section, and across a paragraph break, to put the moves in order; name each move in the handover. |

Kept unchanged: 4 (one spelling variant, the venue's; when the venue is unknown, flag a -ise/-ize mix instead of choosing, and leave the field's own term, e.g. "servitization", as it is), 5 (no staccato, no effect "And"/"But"), 7 (no aphorisms), 9 (calques), 15 and 16 (fixed terms, contractual wording), 17 to 21 (procedure).

**Core Blueprint**

*Register*
1. **Present tense, active voice, "we".** Claims about the method and the field are in the present ("Neural Interpreters factorize..."), and so are findings ("we find that"). Use the past only for a completed procedure ("we sampled"). Use the passive for standard procedure where the actor does not matter ("Information is transferred by sharing the same representation").
2. **One idea per sentence, qualified in place.** Long sentences carry their own conditions through participles and relative clauses ("resulting in", "thereby", "which in turn") and through parentheses: `(i.e., ...)`, `(e.g., ...)`, a short gloss, an abbreviation. Parentheses are normal (15 to 39 per 1,000 words in the sources).
3. **Name and define at first use.** "which we call X", "referred to as", the abbreviation in parentheses at first use, then use the same term everywhere. The abstract and the body count separately: define an abbreviation at its first use in each. Take the expansion from the manuscript's own abbreviations list or abstract, never from memory. Give a formal definition first and a plain gloss right after ("Informally, o can be interpreted as the world state").
4. **Calibrate every claim to its evidence.** Use measured verbs: "we find", "supports hypothesis (1)", "compares favorably", "is competitive with", "performs on par with", "is matched by X in Y". Hedge what is untested ("is hypothesized to require", "can in principle", "might be rendered infeasible"). The sources run at about 1 to 7 hedges and 0 to 2.5 boosters per 1,000 words; keep boosters ("significantly", "crucially") for a tested difference.
5. **No priority or superlative claims without a search.** Write "to our knowledge" and name the closest prior work. Leave out "first", "novel" as a selling word, "by a large margin", "drastic", "exciting" and "paramount", even though some exemplars use them.
6. **Report bounded results.** Say where the method wins and where it does not, with numbers and conditions in the sentence ("outperforms the baselines in 1s2z but is matched by RMCs in 5s3z"; "the full method has ACC 90.4% on CIFAR-10, while removing BCE causes the ACC to drop to 26.2%").
7. **Guide the reader explicitly.** "In this section, we ...", "Recall that", "Note that", "Observe that", "In particular", "namely". Number parallel items inline: "(a) ... (b) ...", "First, ... Second, ...". Point every forward or backward reference at a section, figure or equation.

*Moves per section* (exemplars for each move are in [references/style-profile.md](references/style-profile.md))

8. **Abstract, one paragraph of 5 to 8 sentences:** (1) a field-level goal or fact, (2) "However," the limitation of current approaches, (3) "In this work, we present X, a ... that ...", naming the contribution, (4) how it works in one or two sentences, (5) where it was evaluated and what was found, with calibrated verbs. Optionally close with the one-line takeaway the reader should cite.
9a. **Conceptual and management papers:** moves (5) and (7) of rule 9 merge. The "how" is the theory lens and the research design, stated in one sentence, and the contributions follow in prose as "First, we develop ... Second, we define ... Third, we derive ...", each naming what the step produces (a typology, a definition, propositions) instead of what was shown. Use no bold "Contributions." heading. Tie each contribution to the theoretical conversation it changes.
9. **Introduction:** (1) open on a specific, citable claim about the field, never a generic one; (2) a concrete running example introduced with "consider" that returns later in the paper ("Reconsidering the traffic grid example:"); (3) the gap, opened with "However," and cited; (4) "In this work, we ..." with the idea and its name; (5) how, in enumerated steps ("First, we relax the assumption that ... Second, ..."); (6) the benefits or the questions it answers; (7) contributions as a lettered or bulleted list, each opening with a verb (propose, formalize, evaluate, introduce, ablate) and naming what was shown; (8) optional roadmap, only when the section structure is fixed.
10. **Problem and method:** state the setting formally ("Let X be a metric space ..."), then gloss it plainly, then tie it back to the running example. Declare each assumption and its limits ("as with any inductive bias, their applicability is subject to ..."). Justify each design choice against the obvious alternative: name the obvious route, say why it fails, then the choice ("the obvious idea is to use these labels ... However, experiments show ... Thus we resist the temptation"). Say what could be swapped ("any self-supervised method could be used instead"). Close a component with a one-line role statement where it helps.
11. **Experiments or evidence:** open with the questions the section answers, each pointing to its subsection; state hypotheses with their reasoning ("If X, we should expect Y"). Use run-in bold headings per paragraph: Dataset, Baselines, Training, Evaluation criteria, Results. Justify baseline fairness ("We only show baselines that achieve similar or better validation scores"). Tie each result back by number ("This observation supports hypothesis (1)"). Give every figure caption a one-sentence takeaway.
12. **Related work:** group by theme with a run-in heading per group. For each group: what this line of work does (cited), then how ours differs ("Unlike ...", "In contrast, ...", "Closer to our work, ... However, ..."). Concede priority where it exists ("is nothing new (Becker, 1992)") and credit concurrent work fairly ("Proposed independently of DIM, CPC ... shares some motivations ..., but there are important ways in which CPC and DIM differ").
13. **Conclusion, one or two short paragraphs:** restate the contribution in one sentence ("We proposed X, a ... that ..."), what the evidence shows with the same calibrated verbs, one honest limit, and two or three specific future directions ("One line of work could ...; another direction is ..."). Add no new claims.

*Procedure*

14. Read the venue guidelines and the source material. If the guidelines are not at hand, say so in the handover and do not reconstruct them from memory. List the fixed terms, every number, and the claims with their evidence (Charter §4 evidence gate). A claim without a citation is flagged for the principal; never add a citation from memory.
15. Draft or revise section by section, following rules 8 to 13. Write the abstract and the title last.
16. Run the plain-english pass with the override table.
17. Check: `python3 resources/skills/content/klartext-deutsch/scripts/text_check.py --lang en NEW.md` (add `--compare ORIGINAL.md` when revising). Hits expected and justified in a paper: `contrast frame` in related work and method choices, `ai lexicon` on "robust" used as a measured property. Everything else gets fixed. Read every number against the source; the script misses swapped values.
18. Hand over with the audience line ("Written for: reviewers at <venue>"), the check line, and any concrete content you added, so the principal can strike it.

**Optimizations/Gotchas**
- *(2026-12-13, creation)* Two of the four exemplars share authors (Rahaman, Gondal, Bengio, Schölkopf). Their "Gist:" caption lines, "Role:" summaries and the spectrum-and-middle-ground framing are one group's habits. Use them when they fit; they are not field conventions.
- *(2026-12-13, fresh-context test on a conceptual-paper introduction)* The ML shape leaked in four places: a bold contributions list, method steps that duplicate the contributions, "what was shown" for a paper that derives, and abbreviations defined only in the abstract. Rules 3, 9a and the override for 14 now cover them. The test moved the median from 19 to 22 words and cleared the one text_check hit; run state `output/.runs/20261213-academic-writing-skill/children/test-rewrite/`.
- *(2026-12-13)* **Decided by the principal: the ban stays.** The exemplars use "leverage" and "unlock" (about 0.6 to 0.8 per 1,000 words); papers still use "use", "exploit", "build on".
- Long sentences are not a license for vagueness. A 35-word sentence must still hold one idea; if it holds two, split it.
- The sources are empirical ML papers. Management and social-science venues expect a stated method, theory grounding and often a structured abstract; take those from the venue, keep the moves and the register from here.
- A paper written with model help may need a generative-AI disclosure; check the venue policy before submission.
