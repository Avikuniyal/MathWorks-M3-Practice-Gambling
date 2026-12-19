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

Only Avik and Karthik write paper text.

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
