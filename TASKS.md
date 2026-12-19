> Item numbers match the Priority plan in the team doc: https://claude.ai/artifact/9sy9EEvgP4bTdiFq9FnAKk

> Item numbers match the Priority plan in the team doc: https://claude.ai/artifact/9sy9EEvgP4bTdiFq9FnAKk

# TASKS.md: who does what (Dec 19 practice, 12:45 to 6:30)

Item numbers match the Priority plan in the shared doc. One owner per file.
Files only talk to each other through the CSVs in `data/out/`. Until a real
CSV exists, read its stub from `data/stubs/`.

## Owners

| Person | Codes | Writes | Files they may edit |
| --- | --- | --- | --- |
| Avik | 2.2, 2.3, 2.6, 2.5 (decisions + q2_params.csv by 2:00); designs 2.8 and 2.7 | Q2 method section (after 2:00), exec summary with Karthik (4:30) | `src/q2_params.py`, `paper/` |
| Karthik | 1.1, 1.6 fixes in his Python Q1 | Q1 section, 4.2 assumptions table, 4.3 strengths and weaknesses (start now), exec summary with Avik (4:30) | `src/q1_personas.py`, `paper/` |
| Vicky | 2.4 bet engine; then 2.8 and 2.7 from Avik's designs | Nothing | `src/q2_engine.py`, `src/q2_validate.py` |
| Anirudh | 3.1 to 3.5 metrics and every figure | Figure captions only (Karthik edits them) | `src/q3_metrics.py`, `figures/` |

Only Avik and Karthik write paper text.

## Task details, in order

### Avik: `src/q2_params.py` (critical path, everything downstream waits on this)
1. **2.2 Participation.** P(bettor) = P(account) x P(placed bet | account), from the Siena rows of `data/raw/model_inputs.csv`. Combine age and gender as P(age) x P(gender) / P(all), then check against the anchor "46% of men 18 to 49 bet" and scale down if it overshoots. Write `data/out/q2_participation.csv`.
2. **2.3 Segments.** heavy = 23% of bettors (3+ times a week, about 208 betting days a year), regular = 39% (once or twice a week, about 78 days), casual = 38% (a few times a month or less, about 22 days). bets_per_year = days x bets per day (assumption: 2 to 3). Starting stake_frac_of_di: heavy > regular > casual.
3. **2.6 Bet mix.** Straight edge stays 4.55% (constants.py). To hit the real 10.16% hold with parlays at 29.2% of handle, parlays need about a 23.8% edge, which is 1 - 0.9545^n with n about 5.8 "effective legs." Heavy bettors get more parlays; the handle-weighted average parlay share is 0.292.
4. **2.5 Calibrate.** Scale every stake_frac_of_di by one factor k so total U.S. losses = $16.96B (about 60M bettors, about $281 each). Check the handle-weighted hold = 10.16%. Write `data/out/q2_params.csv`. **Due 2:00.**
5. **2.8 design.** One extra row `kid_on_parent`: heavy-style frequency, high parlay share, staked from the parent's DI, applies only to parent personas, weight pi swept 0% to 30%. Kept outside the national shares so the $16.96B calibration doesn't move.
6. **2.7 design.** Top 1% and top 6% of simulated bettor-years: share of total losses vs U.K. (top 1% -> 36.4%) and Massachusetts (top 6.1% -> 51.3%).

### Karthik: `src/q1_personas.py` and `paper/`
1. **Start writing now:** Q1 section from his results, 4.2 assumptions table, 4.3 strengths and weaknesses.
2. **1.1, 1.6 fixes** (small, between writing): retiree tax story (FICA only applies to wages; if the income is Social Security, fix federal tax and the 65+ deduction instead), switch to the 2025 BLS file, a source line for the 1.109, 9741 and 6953/13318 constants, equivalize the validation. Re-write `data/out/q1_personas.csv` with the **same columns**.
3. **4:30:** exec summary with Avik.

### Vicky: `src/q2_engine.py`, then `src/q2_validate.py`
1. **2.4 Bet engine.** For every persona in q1_personas.csv x every segment in q2_params.csv, simulate 10,000 years, bet by bet:
   - each bet is a parlay with probability parlay_share, otherwise a straight bet
   - stake = stake_frac_of_di x the persona's disposable income
   - straight bet at -110: win with p = 0.5, profit = stake x 100/110; lose the stake otherwise
   - parlay with n = avg_legs (round, or mix floor/ceil to hit the mean): win with p = 0.5^n, profit = stake x (1.909^n - 1); lose the stake otherwise
   - number of bets in the year ~ Poisson(bets_per_year)
   - write `data/out/q2_sims.csv` (label, segment, sim_id, yearly_result)
   - **Tests:** a straight bet's expected profit per $1 = -0.0455; an n-leg parlay's = 0.9545^n - 1 (n=3 -> -0.130). Check both by simulating 1,000,000 single bets.
   - Build on the stub now; rerun on Avik's real q2_params.csv at 2:00.
2. **2.8** once Avik's kid row exists: run it against the parent personas only.
3. **2.7** in `q2_validate.py` from Avik's design.

### Anirudh: `src/q3_metrics.py` and `figures/`
Build everything on `data/stubs/q2_sims.csv` now; switch to the real file around 2:30.
1. **3.1** losses as % of disposable income, per persona and segment.
2. **3.2** debt risk: share of simulated years where loss > disposable income.
3. **3.3** lost wealth: FV = L x ((1 + r)^n - 1) / r (state r; e.g. 5% real, n = 40).
4. **3.4** losses vs BLS entertainment spending for the persona's age.
5. **3.5** kid-on-parent headline, after 2.8.
6. Expected loss per person in a group = p_bettor (from q2_participation.csv) x expected loss per bettor.
Write `data/out/q3_metrics.csv` (label, segment, metric, value) and save every chart in `figures/`.

## Shared CSV contracts (fixed)

| File | Columns | Owner |
| --- | --- | --- |
| q1_personas.csv | label, age, sex, salary, state, adults, kids, disposable | Karthik |
| q2_participation.csv | label, p_bettor | Avik |
| q2_params.csv | segment, share_of_bettors, bets_per_year, stake_frac_of_di, parlay_share, avg_legs | Avik |
| q2_sims.csv | label, segment, sim_id, yearly_result | Vicky |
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
