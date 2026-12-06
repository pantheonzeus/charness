# Evidence — the nine rules, verified 2026-12-05

Source checked: a YouTube talk, "Everything I Learned at McKinsey in 23 Minutes", by a former McKinsey consultant turned CEO coach, loaded into NotebookLM. Three fresh research passes checked every figure, primary sources first (McKinsey articles and books, the papers they cite, official pages). Many McKinsey pages timed out and were read through mirrors and a summarizer, so quotes are not byte-checked; the How read column says which. Full verdict table and URLs: `output/.runs/20261205-nlm-mckinsey-nine-rules/EVIDENCE.md`. Of 21 items, 2 held as stated, 18 held only in part, 1 was not found.

**Quote rule:** quote the Verified form with its source, never the popular version. Where How read says snippet, secondary or mirror, write "reported" or open the source before it goes into a client deliverable (Charter §4 evidence gate).

| Popular version (do not quote) | Verified form (quote this) | Source | How read |
|---|---|---|---|
| "20% of customers generate 80% of profit" | Reported as often more skewed: the top fifth of customers can carry 150–300% of profit while the least profitable lose 50–200%. 80/20 is a heuristic (70/30, 90/10 occur). | Kaplan & Narayanan 2001 (customer-profitability "whale curve") | secondary (encyclopedia summary of the paper) |
| "20% close rate is poor, 34% is best practice" | Average new-logo win rate ≈ 19–21%; define the stage (raw leads vs qualified opportunities) before comparing. | Ebsta × Pavilion 2025 (655k opportunities); Bridge Group | secondary (vendor blog, benchmark roundup) |
| "Entrepreneurs undercharge" (as a finding) | On an average S&P 1500 P&L, +1% price at stable volume ≈ +8% operating profit, ~3x the effect of +1% volume. Says nothing about small firms. | Marn, Roegner, Zawada, McKinsey Quarterly 2003 | source (journal reprint PDF) |
| "Theory of constraints works everywhere" | Goldratt's five focusing steps (The Goal, 1984). A meta-analysis of >80 published cases found gains and no reported failures, mostly in manufacturing; publication bias is likely. | Mabin & Balderstone 2003, IJOPM 23(6) | source (abstract) |
| "5% of roles create 95% of value" | McKinsey's talent-to-value paper: critical roles are mostly 2+ layers below the CEO (one company had >100); 20–30% of their holders are typically poorly matched. 5/95 has no published sample. | Barriere, Owens, Pobereskin, McKinsey 2018 | source for the paper (McKinsey mirror, via summarizer); the blog posts carrying 5/95 were not opened |
| "Top performers are 9x more productive" | McKinsey: "400 percent more productive" (cites O'Boyle & Aguinis 2012); its "800 percent in highly complex jobs" sentence is uncited. The study it cites (Hunter et al. 1990) reports output SD of 19% / 32% / 48% of mean by job complexity. | Keller & Meaney, McKinsey 2017; J. Appl. Psych. 75(1) 1990 | source, parent-checked 2026-12-05 (no footnote on the 800% sentence); Hunter SDs from a secondary record |
| "UPS's no-left-turn rule saves millions" | ORION route optimisation overall: ~100M miles and ~10M gallons a year, $300–400M a year in savings and cost avoidance. Left-turn avoidance is one heuristic inside it. | INFORMS Edelman 2016; UPS | snippet (search summaries of UPS / INFORMS; not opened) |
| "A third of companies move just 1% of their budget" | A third of surveyed companies reallocate ~1% of **capital** a year; the average is 8%. | Atsmon, McKinsey 2016 | source (McKinsey mirror, via summarizer) |
| "Best CEOs ask: what if I moved 10%?" | Not found as a CEO trait. Nearest: start each unit's budget 10% lower and pool it centrally (a recommendation). | Atsmon, McKinsey 2016 | source (McKinsey mirror, via summarizer) |
| "Move >50% of capital in 10 years → 50% more value" | Top-third reallocators (1,616 US firms, 1990–2005) earned ~30% higher annual TRS than the bottom third. Reallocating ≥ 50% of capex among business units over a decade is one of five "big moves". "50% more value": no source. | Hall, Lovallo, Musters 2012; Bradley, Hirt, Smit 2018 | source (McKinsey mirror, via summarizer) |
| "McKinsey studied the 200 best CEOs: they manage sleep and exercise" | 200 is curated (146 after cuts, rebuilt to 200 "because that was a nice, clean number"; 67 interviewed). The book's emphasis: self-discipline over time, recovery after sprints. Fitness routines come from a separate study of 300+ rising CEOs. | CEO Excellence (Dewar, Keller, Malhotra 2022); McKinsey CEO guide 2023 | source (McKinsey CEO guide PDF, third-party mirror) |
| "Devices off 1 h before bed: blue light kills melatonin, dopamine spikes" | Evening screen use is associated with less and later sleep (+1 h/day ≈ 3–5 min less sleep). Lab melatonin effects need bright or long exposure (tablet alone: no significant suppression at 1 h). Blue-filter lenses: very low-certainty evidence. "Dopamine spike": not found. | He et al. 2025 meta-analysis; Wood 2013; Chang 2015; Cochrane 2023 | source (abstracts via Europe PMC; meta-analysis PDF) |
| "Three or more bold moves: odds jump from 8% to 50%" | Middle → top quintile in 10 years: 8% base, 17% with 1–2 of the five moves, **47%** with three. The moves are quantified: M&A ≥ 30% of market cap over 10 years; ≥ 50% capex reallocated; capex top 20% of industry; productivity top 30%; gross margin top 30%. Observational, large listed firms. | Bradley, Hirt, Smit, McKinsey Quarterly 2018 | mirror (Quarterly issue on Slideshare) + 2 search summaries; productivity and margin threshold wording unverified |
| "Colin Powell's 40–70 rule" | "P = 40 to 70 … once the information is in the 40 to 70 range, go with your gut" — from Oren Harari's 1996 primer on Powell (P = probability of success). Not traced to Powell's own writing. | Harari 1996, govleaders.org | source (Harari 1996, republished) |
| "The average person loses a quarter of their time to distraction (EIU)" | EIU 2020, sponsored by Dropbox: 600 US knowledge workers + an economic model → 581 h/year, 28% of working hours. A modelled estimate. | "In Search of Lost Focus", EIU 2020 | mirror (machine-translated PDF) + press coverage |
| "90 minutes is the optimal focus unit" | Evidence supports a protected, uninterrupted block of an hour or two; 90 is a convention. Interrupted work gets done faster at the cost of more stress (Mark et al. 2008). The talk's author sells a "90-Minute Method" book. | CHI 2008; ultradian reviews (animal, irregular) | source (abstracts) |

## Which rule went where
| Rule | Form | Where |
|---|---|---|
| 1 Recursive 80/20 | Blueprint step | `leverage-focus` step 3 |
| 2 Decompose into drivers | Blueprint step + house addition | `leverage-focus` step 2; `growth-barriers` |
| 3 Find the real constraint | Blueprint step + house addition + harness rule | `leverage-focus` step 4; `growth-barriers`; `harness-upgrade-scout` step 4 |
| 4 Critical roles | House addition | `operating-model-design` |
| 5 Pay for top performers | House addition (with its limit) | `operating-model-design` |
| 6 Reallocate | House addition | `portfolio-review` |
| 7 Energy like an athlete | Not adopted (no consumer in the harness) | — |
| 8 Big moves + 40–70 | House additions; principal-only decision rule | `strategic-options`, `decision-memo`; `leverage-focus` step 7 |
| 9 Protected focus block | Blueprint step | `leverage-focus` step 5 |
