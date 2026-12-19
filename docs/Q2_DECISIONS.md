# Q2 model decisions (final for the Dec 19 practice)

Every number below is fixed. Do not change one without writing the reason here.
Lookup table: `data/raw/q2_lookup.csv` (participation, segment mix and parlay share by age band x sex).

## The model in one paragraph
Each simulated bettor-year belongs to one persona (age, sex, income) and one frequency segment. The number of bets is Poisson around the segment's yearly count, times a per-bettor activity factor. Every bet is a parlay with the persona's parlay probability, otherwise a straight bet. Stake per bet = base fraction x household income x segment stake multiplier x a per-bettor stake factor. One base fraction is set so 23.6M legal bettors lose $16.96B in total, which is $719 each on average.

## Decisions

| # | Decision | Value | Source | Sensitivity |
|---|---|---|---|---|
| 1 | Stake scales with **household income**, not disposable income | stake = b x income x mult x L | DI can be <= 0; NJ county data show heavy share tracks income | none |
| 2 | Participation (past-year online bettor) | Siena 2026 shape by age x sex, level scaled to Pew 10% (x 0.4462) | Siena ASFS 2026 Q29/Q35; Pew Jul 2025 | none |
| 3 | Four frequency segments, mix varies by age and sex | national 23/39/20/18% (heavy/weekly/monthly/occasional) | Siena ASFS 2026 Q36 by age and sex | none |
| 4 | Bets per year by segment | heavy 510 (year-round, 156 days x 3.27/day), weekly 119, monthly 29, occasional 3; mean ~170 | Nelson et al. 2021 bets/day; x 0.326 active-weeks for non-heavy; mean checked vs NJ 2019 (~149), NY 2025 (~159), national handle / ($42 x 23.6M) = 169 | heavy at 68 days (seasonal) |
| 5 | Heavy bettors stake more per bet | stake_mult heavy 1.5, others 1.0 | NJ DGE/Rutgers: 1.90x (2019), 1.37x (2021) | 1.0, 1.9 |
| 6 | Parlay share of handle | national 31.4%; varies by age and sex (lookup), same across segments | Illinois 2025 full year ($4.86B / $15.49B); NJ 2025 32%; NJ 2021 age/sex gradient; NJ heavy 27.4% vs others 26.2% | 29%, 35% national |
| 7 | House edge | straight: p_win 0.4968 at -110 (5.16% edge). Parlay: 5 legs, each a fair coin at -110, wins 1/32, profit 24.38x (20.77% edge). Model hold 10.06% vs actual 10.16% | Illinois 2025 non-parlay hold 5.16%; Juice Reel avg legs 5.0 (Jan 2024), Whelan 2026 median 5 | 4 and 6 legs |
| 8 | Bettor count and calibration | 23.6M legal-book bettors (262M adults x 10% x 0.9); calibrate total expected losses to $16.96B -> $719 per bettor; income lognormal median $74.9k, sigma 0.658 (mean $92.9k) | Pew 10% online past year; AGA: 1 in 10 bettors illegal-only; AGA 2025 handle/revenue; S&P 2025 bettor income brackets | add offshore: 26.2M bettors, $21.96B -> $838 |
| 9 | Kid picks for a bettor parent | fraction w of the parent's bets are picked by a teen, using the 18-34 male parlay share (35.7%); parent's money, frequency and stake unchanged; w swept 0, 0.25, 0.5, 0.75, 1; population share pi swept 0 to 12.5% | Common Sense 2025: ~1 in 8 boys 11-17 bet on sports; Mott: 1 in 6 parents wouldn't know | w and pi are the sweep |
| 10 | Validation (pass bands set BEFORE running) | see table below | Bloomberg 2026, MA, NJ, UK, Auer & Griffiths 2026 | |
| 11 | Within-segment spread (needed or concentration is unrealistically flat) | activity factor M ~ lognormal mean 1, sigma 1.1; stake factor L ~ lognormal mean 1, sigma 1.0; both drawn once per bettor-year | sigma_M: NJ 2021 high-intensity bets mean/median 6,290/3,433; sigma_L chosen so total stake spread (income 0.66 + L 1.0 -> 1.2) and handle spread (~1.6) sit at Siena's spread of largest daily wins (1.4 to 1.6) | sigma_L 1.6 (NJ mean/median wager upper bound) |

### Derived numbers (for the paper)
- Base stake fraction b = 719 / (92,900 x 228.7 x 0.1006) = 3.36e-4 of household income per bet (228.7 = sum of share x mult x bets).
- Average bet = $31.25 x 228.7 / 170 = $42.0 (matches NY 2025 $42).
- Edge check: 0.314 x 20.77% + 0.686 x 5.16% = 10.06%.
- Kid effect, 50-64 male parent (parlay 19.3%): edge 8.17% -> 9.45% at w = 0.5 (+16%) -> 10.73% at w = 1 (+31%).

## Validation (Call 10)
Pass bands were set before the run. If a check fails, report it and explain it; never retune a number to pass.

| Check | Target | Pass band | Pre-check result (quick sim, flat parlay share) |
|---|---|---|---|
| V1 Bloomberg 29 states: least active 2/3 of bettors (by handle) share of losses | 2.7% | 1.35% to 5.4% | 4.0% pass |
| V2 Massachusetts: top 6.1% by number of bets, share of losses | 51.3% | 35% to 65% | 52.8% pass |
| V3 NJ: top 4.3% by handle, share of handle (same source as sigma_M, label it) | 58% (2021), 66% (2019) | 50% to 75% | 63% pass |
| V4 U.K.: top 1% share of losses (U.S. should be at least as concentrated) | 36.4% | >= 30% | 44.5% pass |
| V5 Ceiling: U.S. online casino, top 20% of money bet in one month | 95% | below 95% | 90.3% pass |
| C1 By construction, not validation: hold 10.06%, avg loss $719, avg bet ~$42, mean bets ~170 | | | |

Q3 output from the same run: about 24% of bettors finish the year up, vs 39% of bettors who say they win more than they lose (Siena 2026).

## Limitations to write up
- No rural/urban dimension. NJ 2019: rural counties participate at 0.57-0.75x their population share; heavy share runs 3.6% (Salem) to 7.6% (Bergen), tracking income more than rurality. Rural/Southern states lean harder on parlays (BetGenius retail stakes: Arkansas $25 vs NY $129).
- European bets-per-day (Nelson 2021) used for the U.S.; Auer & Griffiths 2026 show the U.S. is more concentrated than every European market, so European intensity is a lower bound.
- NJ 2021 bet counts are not a national benchmark: ~26% of NJ bettors lived out of state before NY mobile launched.
- Siena's gender gap is wider than Pew's for young adults (model women 18-34 at 7% vs Pew 16% for women under 30).
- Offshore figures come from the legal industry's trade group.
- Income spread and the stake factor may overlap (income is in both the persona and the NJ wager spread).

## Sources
- Siena ASFS 2026 crosstabs: https://sri.siena.edu/wp-content/uploads/2026/04/ASFS2026-Crosstabs-Release-2-Sports-Betting.pdf
- Pew 2025: https://www.pewresearch.org/short-reads/2025/10/02/americans-increasingly-see-legal-sports-betting-as-a-bad-thing-for-society-and-sports/
- AGA illegal market 2025: https://www.americangaming.org/new-aga-analysis-reveals-illegal-gaming-remains-nearly-a-third-of-the-u-s-market/
- S&P Global 2025 bettor profile: https://www.spglobal.com/market-intelligence/en/news-insights/research/who-are-americas-sports-bettors
- NJ DGE/Rutgers CY2019: https://www.nj.gov/oag/ge/2024news/2020sportswagerreportrevised121523.pdf
- NJ DGE/Rutgers CY2020: https://www.nj.gov/oag/ge/2025news/2021SportsFinal022525.pdf
- NJ DGE/Rutgers CY2021: https://www.nj.gov/oag/ge/2026news/2022SportsFinal082526.pdf
- Illinois 2025 parlays: https://www.ingame.com/?p=43647 ; Illinois 2025 totals: https://www.covers.com/betting/usa/illinois/betting-revenue-tracker
- Whelan 2026, parlays: https://www.karlwhelan.com/Papers/Parlays.pdf
- Juice Reel legs via Covers: https://www.covers.com/industry/sports-betting-parlay-mix-increase-profitability-growth-april-2024
- Nelson et al. 2021: https://pmc.ncbi.nlm.nih.gov/articles/PMC8997203/
- Auer & Griffiths 2026: https://doi.org/10.1016/j.actpsy.2026.106864
- Bloomberg 29-state finding via CDC Gaming: https://cdcgaming.com/brief/analysis-finds-sports-betting-platforms-make-almost-all-their-revenue-off-problem-gamblers/
- Massachusetts via CDC Gaming: https://cdcgaming.com/brief/bloomberg-analysis-of-massachusetts-sports-betting-spending-leaves-a-lot-unanswered/
- Common Sense Media 2026: https://www.commonsensemedia.org/press-releases/common-sense-media-releases-new-research-on-adolescent-boys-gambling-habits-0
- BetGenius state stakes: https://www.bettingusa.com/betgenius-sports-betting-trends/
