---
id: plain-english
aliases: [plain-english]
name: "Plain English — clear, confident business English for every text"
category: content
description: Language pass for every English text that goes to a reader (proposal, deck, mail, report, post) — direct like a capable partner in conversation, without AI staccato, stacked "not X but Y" frames, aphorisms, AI vocabulary or German-English calques; facts, numbers and structure stay exact, headlines state the benefit. Shares the klartext-deutsch check script.
triggers: [english text, in english, edit this text, polish the english, proofread, tighten the copy, sounds like ai, ai slop, rewrite in english, english version, translate to english, deck copy, english mail, plain english]
tags: [writing, english, style, anti-slop, proposals, decks]
related: ["[[klartext-deutsch]]", "[[communication-architecture]]", "[[proposal-challenger]]", "[[academic-paper-style]]"]
status: active
version: 2
created: 2026-12-12
updated: 2026-12-13
scripts: [../klartext-deutsch/scripts/text_check.py]
---

# Plain English

**Contract**
- **Input:** an English text that goes to a reader: proposal, slide copy, mail, report, memo, LinkedIn post, concept. Either someone else's text to revise or your own draft before handover.
- **Output:** the revised text at its destination (a new version in `output/`, never overwritten) and one check line with the hits from `text_check.py --lang en` before and after.
- **Allowed tools/artifacts:** read, write, `resources/skills/content/klartext-deutsch/scripts/text_check.py`.
- **Done when:** every rule below has been applied, `text_check.py` shows only justified hits (scope negations, deliberately short sentences), the `--compare` number diff is empty or every difference is intended, and facts, numbers, prices, packages and structure match the original.

**Triggers/Context**
- **Always** (Charter §2, language pass): every English text that someone other than the principal-in-chat will read. That covers deliverables, decks, proposals, mail, posts and reports, whether or not anyone asks for it.
- Not for: conversation with the principal (Soul.md governs that), code, quotes and ingested text (sources are quoted, never reworded), contract text taken over verbatim.
- German texts: [[klartext-deutsch]].
- Academic papers (manuscripts, sections, abstracts for a journal or conference): [[academic-paper-style]] sets the register and structure first. Its override table replaces rules 1 to 3, 6, 8 (technical terms only), 10, 11 to 13 and part of 14 (sentence order) for the paper; every other rule here still applies.

**Core Blueprint**

*Tone*
1. Write the way a capable partner talks in a client meeting: clear, concrete, no marketing pathos. Readers are executives and functional leads, and you write as their peer.
2. **Address** the reader as "you", and say "we" for the team that does the work. Keep the register the existing text or correspondence uses.
3. **Rhythm:** varied sentences that flow. Join related thoughts with a comma, a relative clause or a conjunction. Aim for 8 to 22 words per sentence, mixed.
4. **Spelling:** follow the document or the recipient. Otherwise use US English throughout, and never mix the two.

*Banned*

5. **No AI staccato.** No two- or three-word sentences for drama ("Knowledge first. Always."). No sentences that open with "And" or "But" just for effect. No "Full stop." No headline built from two fragments.
6. **Contrast frames kept to a minimum.** "Not X, but Y", "It's not about X, it's about Y", "X, not Y", "instead of", "rather than": at most one per page or slide. Say what we do. **Exception:** a negation stays when it fixes a commitment or scope ("The system approves nothing", "Design only, no build", "No commitment to the customer without sign-off").
7. **No aphorisms.** Cut them or make them specific to the case. Examples: "Technology alone changes nothing", "Change is about people", "Culture eats strategy for breakfast", "In today's fast-paced world", "At the end of the day", "The future is now". Specific means: "In this project, the rule set, the roles and the platform are designed together."
8. **No AI vocabulary:** delve, leverage (as a verb), seamless, robust, unlock, empower, harness, landscape, journey, game-changer, cutting-edge, tapestry, testament, pivotal, elevate, streamline, holistic, synergy, "it's worth noting", "here's the thing", "let's dive in", "in conclusion". Pick the plain word: use, smooth, reliable, enable, field, change, new.
9. **No German-English calques.** The principal writes in German first, so check these:

   | instead of | write |
   |---|---|
   | the actual status (aktuell) | the current status |
   | eventually (eventuell) | possibly, perhaps |
   | since 3 years (seit) | for 3 years |
   | informations, advices | information, advice |
   | on the other side (andererseits) | on the other hand |
   | it gives (es gibt) | there is, there are |
   | consequent(ly) (konsequent) | consistent(ly) |
   | make a photo | take a photo |
   | control (kontrollieren = check) | check, verify |
   | until Friday (bis = deadline) | by Friday |
   | we have to discuss (müssen) | let us discuss, we need to agree |

10. **Typography:** em or en dashes as a style device at most once per page; use a comma or a full stop instead. Ranges (weeks 4–6) are not a style device. Bold only for the lead word of a list item or one key figure.

*Headlines*

11. Every headline is a statement in sentence case that names a concrete benefit, never a slogan ("In three weeks you know whether it works and what it costs", not "Discovery & Architecture").
12. A headline never promises a number or result the text does not back, and never contradicts the rest of the page. For simulations or sample data, keep the conditional ("This is how … could look").
13. The headline fits its space. A 16:9 slide at 28 pt usually holds one line, about 55 to 60 characters. Measure before you deliver.

*What stays exactly the same*

14. All substance, numbers, prices, dates, packages, names and the structure (order, sections, slides) stay exact. Cut where the text is padded.
15. Fixed terms stay: product names, defined terms and anything that appears in graphics, screenshots or table headers. The body text has to match the graphics.
16. Contractual wording is never reinterpreted ("remain with you" is not "belong to you", "indicative" is not "fixed price").

*Procedure*

17. Read the original and list its fixed terms and every number.
18. Revise section by section, headlines last.
19. Check: `python3 resources/skills/content/klartext-deutsch/scripts/text_check.py --lang en NEW.md --compare ORIGINAL.md`. Work through each hit: cut it, rephrase it, or keep it with a reason. The number diff counts every number and must be empty or show only intended changes. It cannot see swapped values (two prices trading places): read prices, dates and assignments against the original. For text written from scratch, skip `--compare`.
20. Name any concrete content you added while making text specific, so the principal can strike it.
21. Hand over with the audience line ("Written for: …") and a check line, e.g. "text_check: 14 → 3 hits, all scope negations; number diff empty, prices read against the source."

**Optimizations/Gotchas**
- *(2026-12-12, 28-slide proposal deck)* Most slides only have room for a one-line headline. A 90-character benefit sentence wraps over the content. Measure first, then write.
- If a revised text does not fit its box, the original text stays. The font size is not reduced.
- Negations that fix scope are not contrast frames under rule 6. Cutting them changes the offer.
- Read the headline and the closing line of a page together; they must not contradict each other.
- The script counts patterns and does not understand meaning. A clean run does not replace reading, and a justified hit is not an error.
- Translating from German: translate the meaning, then apply this skill. A literal translation carries German sentence order and calques over.
