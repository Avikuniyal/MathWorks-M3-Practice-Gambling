# TASKS.md: who does what (Dec 19 practice, 12:45 to 6:30)

Item numbers match the Priority plan in the shared doc. One owner per file.
Files only talk to each other through the CSVs in `data/out/`. Until a real
CSV exists, read its stub from `data/stubs/`.

## Owners

| Person | Codes | Writes | Files they may edit |
| --- | --- | --- | --- |
| Avik | 2.2, 2.3, 2.6, 2.5 (decisions + q2_params.csv by 2:00); designs 2.8 and 2.7 | Q2 method section (after 2:00), exec summary with Karthik (4:30) | `src/q2_params.py`, `paper/` |
| Karthik | 1.1, 1.6 fixes in his Python Q1; add one parent persona (45-54, two kids, one aged 14-17) | Q1 section, 4.2 assumptions table, 4.3 strengths and weaknesses (start now), exec summary with Avik (4:30) | `src/q1_personas.py`, `paper/` |
| Vicky | 2.4 bet engine; then 2.8 and 2.7 from Avik's designs | Nothing | `src/q2_engine.py`, `src/q2_validate.py` |
| Anirudh | 3.1 to 3.5 metrics and every figure | Figure captions only (Karthik edits them) | `src/q3_metrics.py`, `figures/` |

Paper writing split 35/30/20/15: Karthik, Avik, Anirudh, Vicky. Vicky's text is checked by Avik; Anirudh's goes in as written. Full split in "Paper plan" below.

## Task details, in order

### Avik: `src/q2_params.py` (critical path, everything downstream waits on this)
All Q2 numbers are decided in `docs/Q2_DECISIONS.md`. This file only turns them into CSVs.
1. **2.2 + 2.3 Participation and segment mix.** For each persona in q1_personas.csv, look up its age band and sex in `data/raw/q2_lookup.csv` and write `data/out/q2_participation.csv` (label, p_bettor, share_heavy, share_weekly, share_monthly, share_occasional, parlay_share).
2. **2.3 Segment table.** Write `data/out/q2_params.csv`:

   | segment | bets_per_year | stake_mult |
   | --- | --- | --- |
   | heavy | 510 | 1.5 |
   | weekly | 119 | 1.0 |
   | monthly | 29 | 1.0 |
   | occasional | 3 | 1.0 |

3. **2.5 Calibration.** base_frac b = 3.36e-4 (stake per bet = b x household income x stake_mult x L). Recompute it in code from: avg loss $719, mean income $92,900, sum(share x mult x bets) = 228.7, edge 0.1006. Print the check: average bet ~$42.
4. **2.8 Kid row design (Decision 9).** For the parent persona only: fraction w of bets use parlay_share 0.357 instead of the persona's; w in {0, 0.25, 0.5, 0.75, 1}.
5. **2.7 Validation design (Decision 10).** Pass bands are fixed in Q2_DECISIONS.md. Hand them to Vicky.
6. **After 2:30: write the Q2 method section** from Q2_DECISIONS.md (Avik + Karthik only write).

### Karthik: `src/q1_personas.py` and `paper/`
1. **Start writing now:** Q1 section from his results, 4.2 assumptions table, 4.3 strengths and weaknesses.
2. **1.1, 1.6 fixes** (small, between writing): retiree tax story (FICA only applies to wages; if the income is Social Security, fix federal tax and the 65+ deduction instead), switch to the 2025 BLS file, a source line for the 1.109, 9741 and 6953/13318 constants, equivalize the validation. Re-write `data/out/q1_personas.csv` with the **same columns**.
3. **4:30:** exec summary with Avik.

### Vicky: `src/q2_engine.py`, then `src/q2_validate.py`
1. **2.4 Bet engine.** For every persona x segment, simulate 10,000 bettor-years:
   - draw once per bettor-year: L ~ lognormal(mean 1, sigma 1.0) and M ~ lognormal(mean 1, sigma 1.1). Lognormal with mean 1: exp(Normal(-s^2/2, s)).
   - number of bets ~ Poisson(bets_per_year x M)
   - stake = base_frac x household income x stake_mult x L
   - each bet is a parlay with probability parlay_share (the persona's, from q2_participation.csv), otherwise straight
   - straight at -110: win with p = 0.4968, profit = stake x 100/110; else lose the stake
   - parlay: 5 legs, wins with p = 1/32, profit = stake x 24.38 (= 1.90909^5 - 1); else lose the stake
   - write `data/out/q2_sims.csv` (label, segment, sim_id, yearly_result, handle, n_bets)
   - **Tests:** straight expected profit per $1 = -0.0516; parlay = -0.2077. Check both with 1,000,000 single bets.
2. **2.8** once Avik's kid row exists: run it against the parent personas only.
3. **2.7** in `q2_validate.py`: national run weighted by p_bettor and income, then V1 to V5 from Q2_DECISIONS.md. Print pass/fail. Never change a parameter to make one pass.

### Anirudh: `src/q3_metrics.py` and `figures/`
Build everything on `data/stubs/q2_sims.csv` now; switch to the real file around 2:30.
Losses are per (persona, segment). Per-persona expected loss = p_bettor x sum over segments of share_segment x expected loss in that segment.
1. **3.1** losses as % of disposable income, per persona and segment.
2. **3.2** debt risk: share of simulated years where loss > disposable income.
3. **3.3** lost wealth: FV = L x ((1 + r)^n - 1) / r (state r; e.g. 5% real, n = 40).
4. **3.4** losses vs BLS entertainment spending for the persona's age.
5. **3.5** kid-on-parent headline, after 2.8.
Write `data/out/q3_metrics.csv` (label, segment, metric, value) and save every chart in `figures/`.

## Q2 decisions
All final, with sources, in `docs/Q2_DECISIONS.md`.

## Paper plan (section by section, in paper order)
Write in the shared doc. Every number comes from `docs/Q2_DECISIONS.md` or a CSV in `data/out/`, never from memory.
Structure copied from the 2025 and 2026 champion papers. Each question uses the same skeleton: Defining the Problem, Assumptions, Variables and Parameters, Model Development, Results, Discussion, Sensitivity Analysis and Validation, Strengths, Weaknesses and Refinement.
- **Assumptions are a numbered list (A1, A2, ... running through the whole paper), each followed by its justification and citation.** Not a table. Both champions did it this way.
- **Variables table per question:** symbol, definition, unit, value.
- **Link the questions explicitly.** Q2 uses Q1's personas and income; Q3 uses Q2's losses and Q1's disposable income. Judges said in 2025 that treating the questions as independent hurt papers.
- **Sensitivity:** perturb each key parameter (5-10% is standard, plus our named alternatives) and say which one moves the answer most.
- **Format rules (official):** main body 20 pages max (cover, AI statement, exec summary, contents, references and appendix don't count; going over = no scholarships). At least 11 pt, 1-inch margins, header "Team #___, page x of y", no names or school, single PDF under 10 MB. Order: cover, AI statement (under 1 page), exec summary (1 page, minimal technical language), contents, body, references, appendices.
- **Page budget for the 20-page body:** Q1 ~5, Q2 ~8, Q3 ~5, conclusion ~1, 1 spare.

| # | Section | Owner | What goes in it | Length |
| --- | --- | --- | --- | --- |
| 0 | Statement of AI use (before the exec summary) | Anirudh | Which tools, for what (code generation, data lookup), and that every modeling decision and all text are the team's | under 1 page |
| 1 | Executive summary | Avik + Karthik, written LAST (4:30) | One paragraph per question: approach in one line, headline number(s), one caveat. Q1 disposable income range across personas; Q2 average loss $719 and the persona spread; Q3 headline + perception gap (about 24% end the year up vs 39% who think they win) | 1 page |
| 2 | Table of contents | Vicky | Headings + page numbers, updated at the end | |
| 3 | Global definitions and assumptions | Karthik | Disposable vs discretionary income (prompt means discretionary); "bettor" = past-year legal online bettor; year = 2025 dollars; personas listed once | half page |
| Q1.1 | Q1 restatement | Karthik | What "disposable income" means here and what the model outputs | 3-4 lines |
| Q1.2 | Q1 assumptions (A1...) | Karthik | Tax rules, BLS essentials, OECD equivalence scale, elasticity; each with justification + citation | |
| Q1.3 | Q1 variables table | Vicky (copies from Karthik's code) | Symbol, meaning, units | |
| Q1.4 | Q1 model | Karthik | Tax function, essentials by age, equivalence scale formula, elasticity fit (equations shown) | |
| Q1.5 | Q1 results | Karthik | Persona table + one figure (Anirudh) | |
| Q1.6 | Q1 discussion | Karthik | What the persona results mean; which inputs drive disposable income; how Q2 uses them | |
| Q1.7-1.8 | Q1 sensitivity + validation, strengths/weaknesses/refinement | Karthik | Equivalized check vs BLS; what moves the answer most | |
| Q2.1 | Q2 restatement | Avik | Yearly gain or loss for one person from demographics and risk tolerance; "risk tolerance" = frequency segment + stake spread | 3-4 lines |
| Q2.2 | Q2 assumptions (continue numbering) | Karthik | Decisions 1-11 from Q2_DECISIONS.md, one row each: assumption, justification, source | |
| Q2.3 | Q2 variables table | Vicky (copies from Q2_DECISIONS.md) | p_bettor, segment shares, bets/yr, stake_mult, b, L, M, parlay share, p_win, legs | |
| Q2.4 | Q2 model | Avik | Participation, segments, stake equation, bet outcomes (edge derivations), calibration of b, Monte Carlo setup | |
| Q2.5 | Q2 results | Avik | Expected loss and spread per persona, P(finish the year up), one distribution figure (Anirudh) | |
| Q2.5b | Q2 discussion | Avik | What drives a person's loss (frequency, stake, parlay share); why most bettors lose and about 1 in 4 end up | |
| Q2.6 | Q2 validation | Vicky (Avik checks wording) | V1-V5 table: target, pass band, result, pass/fail, one line on any failure | |
| Q2.7 | Q2 sensitivity | Anirudh | Tornado or table: sigma_L 1.6, heavy 68 days, legs 4/6, parlay share 29/35%, stake_mult 1/1.9, offshore case | |
| Q2.8 | Kid-picks extension | Avik | Parent persona, w sweep, edge rise (+13% or +31% depending on persona age), pi sweep for the population | |
| Q2.9 | Q2 strengths and weaknesses | Avik | Limitations list from Q2_DECISIONS.md | |
| Q3.1 | Q3 restatement + metric choice | Avik | Why these metrics measure "impact" | 3-4 lines |
| Q3.2 | Q3 assumptions | Vicky (Avik checks wording) | Return rate for lost wealth, horizon, debt-risk definition | |
| Q3.3 | Q3 metrics defined | Anirudh | 3.1-3.5 metrics with formulas (loss % of DI, debt risk, FV formula, vs entertainment spending, perception gap) | |
| Q3.4 | Q3 results | Anirudh | Numbers from q3_metrics.csv, figures + captions | |
| Q3.4b | Q3 discussion | Anirudh | Who is hit hardest and why; perception gap | |
| Q3.5 | Q3 sensitivity | Anirudh | r and horizon for lost wealth; offshore case | |
| Q3.6 | Q3 strengths and weaknesses | Karthik | | |
| 4 | Conclusion | Karthik | Summary of the three answers + Further studies (what we'd do with more time/data) | ~1 page |
| 5 | References | Vicky | Every url in model_inputs.csv + Q2_DECISIONS.md sources, one consistent style, numbered in order of first use | |
| 6 | Code appendix | Vicky | Each src file, labeled | |
| - | All figures and their captions | Anirudh | Every figure: number, title, axis units, one-sentence caption saying what to notice | |
| - | Figure/table placement + numbering | Vicky | Every figure and table numbered, referenced in the text at least once | |
| - | Number check | Vicky | Every number in the text matches the CSV or Q2_DECISIONS.md; list mismatches for the section owner | |
| - | Final read (swap) | Avik reads Karthik's sections, Karthik reads Avik's | Consistency, length, every claim has a number or source | |

### Writing balance (target 35 / 30 / 20 / 15 of ~18 page-units)
- **Karthik (~6.3, 35%):** section 3, all of Q1 except the variables table (~3.7), Q2.2 assumptions table (1), Q3.6, conclusion, half the exec summary.
- **Avik (~5.2, 29%):** Q2.1, Q2.4 model (2), Q2.5 results (1), Q2.8 kid extension, Q2.9, Q3.1, half the exec summary.
- **Anirudh (~3.75, 21%):** AI statement, Q2.7 sensitivity, Q3.3 metrics, Q3.4 results, Q3.5 sensitivity, all figures + captions. Goes in as written.
- **Vicky (~2.65, 15%):** table of contents, Q1.3 + Q2.3 variables tables, Q2.6 validation, Q3.2 assumptions, references, code appendix, number check. Avik checks every line of his text before it goes in.
Final read is a swap: Avik reads Karthik's sections, Karthik reads Avik's.

### Order today
1. Now: Avik Q2.1, Q2.4, Q2.8, Q3.1; Karthik Q1 + section 3 + Q2.2; Anirudh section 0 + Q3.3; Vicky Q1.3, Q2.3, Q3.2, references.
2. When q2_sims.csv is real: Avik Q2.5 + Q2.9; Anirudh Q2.7, Q3.4-Q3.5 + figures; Vicky Q2.6.
3. 4:30: exec summary (Avik + Karthik). Vicky: placement, numbering, number check, TOC.

## Shared CSV contracts (fixed)

| File | Columns | Owner |
| --- | --- | --- |
| q1_personas.csv | label, age, sex, salary, state, adults, kids, disposable | Karthik |
| q2_participation.csv | label, p_bettor, share_heavy, share_weekly, share_monthly, share_occasional, parlay_share | Avik |
| q2_params.csv | segment, bets_per_year, stake_mult, base_frac | Avik |
| q2_sims.csv | label, segment, sim_id, yearly_result, handle, n_bets | Vicky |
| q3_metrics.csv | label, segment, metric, value | Anirudh |

## Timeline
- 12:45 start
- 2:00 checkpoint: Avik's real q2_params.csv lands; Vicky reruns the engine
- 2:30 Anirudh switches to the real q2_sims.csv
- 3:30 checkpoint
- 4:30 Avik + Karthik write the exec summary; numbers go into the paper
- 5:00 checkpoint; no new modeling after this
- 6:30 done, then a 15 min retro

## Cut today
1.7 to 1.9, 1.11, 2.9 to 2.12, 3.6 to 3.8. Only if every item above is done.
