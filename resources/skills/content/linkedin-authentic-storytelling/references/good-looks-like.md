# Good looks like: the target style

*Added 2026-12-26. The principal named 29 public posts by five authors as the target ("my personal how does good look like"). This file is the distilled target; the full analysis with every post, its numbers and the reasoning is `output/linkedin/good-looks-like-2026-12-26.md` (raw data in `output/.runs/20261226-linkedin-good-looks-like/`). Read it before drafting. Where it and an older rule in SKILL.md disagree, SKILL.md has already been changed to match it (v12).*

*Evidence tier: 29 hand-picked posts, reactions per 1,000 followers, compared mostly inside each author's own feed. Why a post won is a reading of text and numbers, not a measured cause. It is craft guidance like the Tier-3 sources in `engagement-learnings.md`, never a scorer weight.*

## The exemplars

| Author | What to take | What not to take |
|---|---|---|
| Ethan Mollick | The thing itself in line one; first-person demos; one sentence that prices the change ("impossible just a couple months ago"); the limit said out loud ("not at the level of Hollywood") | Bare link shares (his weakest posts) |
| Ryan Law (Ahrefs, `/in/thinkingslow`) | Field reports from own experiments with number, sample size and caveat; "non-predictions": claim only what you already see; credit the colleague | The all-lowercase signature; product-launch lists |
| Karen Hao | A thesis held for years, so one line suffices when an unlikely authority adopts it; own launches that name every collaborator | The activist register |
| Jasmin Alić | A concrete personal number in line one; short sentences; a real photo of you at work | Emoji, "(Repost ♻️)", "P.S. <question>" bait: creator register, not operator |
| Ryan Law (Grab, `/in/ryanlawrlhh`) | A reversal stated in one plain line ("from Head of Engineering back to IC") | Event plugs and hiring posts |

## Eight traits

1. **The first line is the payoff.** No warm-up.
2. **Proof from your own hands.** "I did X, Y happened", with a number. Four of five feeds have a first-hand post on top.
3. **Say what you don't know, inside the post.** The caveat makes the claim believable; it is the no-oversell line in public.
4. **One claim someone can argue with.** The comments come from there (Mollick's "no progress in writing or humour": 160 comments).
5. **An artifact does half the work.** A diagram, a map, a highlighted primary source, a real photo.
6. **Name the people.** Credit whoever did the work.
7. **Length follows substance.** Under 70 words with an artifact, or 250–420 words of real content. Padding never.
8. **Hold a thesis long enough that the world can prove you right.** Consistency across posts is what lets a short one land.

**What loses** (inside each author's feed): promoting a guide, event or vacancy; pointing at someone else's work with no stake of your own; a story about someone else where the point arrives late.

## Four formats

Each needs a real moment; never the LinkedIn agents themselves as material (memory `no-ai-authorship-in-posts`).

| Format | Model posts | Shape | Length |
|---|---|---|---|
| **Field report** | Ahrefs FAQ experiment; Mollick's build logs | What we did, the result with its number, what I'm not sure of, what I'd do in your seat | 150–320 words |
| **Exhibit** | Mollick's "horrendogram" and road-grid map; Hao's encyclical page | One artifact, what it shows, one dry line | under 60 words |
| **Non-prediction** | Ahrefs "2027 non-predictions" | Things I already see happening that most boards or CTOs haven't seen yet: 4–6 numbered claims, each with its mechanism, closing on a real question | 250–420 words |
| **Reversal** | Grab "back to IC"; Alić "100,000 kilometers" | One line on a move or number that runs against expectation, then two or three lines of context | under 120 words |

The tight ABT (SKILL.md §2) stays the spine for story posts; Field report and Reversal fit inside it. Exhibit and Non-prediction are not ABT-shaped and are not run through `abt_check.py`.

## Self-check before shipping

- Does line one carry the payoff?
- Is the proof first-hand, with a number?
- Is the caveat in the post?
- Is there one claim a peer could push back on?
- Does the artifact (if any) carry its share, and is it yours or public and sourced?
- Is everyone who did the work named?
