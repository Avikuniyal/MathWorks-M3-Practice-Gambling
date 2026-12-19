# Owner: Vicky (design: Avik) | item 2.7 | prints pass/fail, writes no CSV
"""Item 2.7: check the Q2 model against outside data (Decision 10).

The six personas are not a sample of U.S. bettors, so q2_sims.csv cannot be
used here. This simulates a national population of bettor-years with the same
engine, then runs checks V1 to V5 from docs/Q2_DECISIONS.md.

    python src/q2_validate.py               run the checks
    python -m pytest src/q2_validate.py     run the tests

Never change a model number to make a check pass. Report the failure.
"""
import numpy as np
import pandas as pd

from constants import SEED
from q2_engine import input_path, simulate_bettor_years

N_BETTORS = 200_000
CHUNK = 20_000  # simulate in pieces to limit memory

# Who the national population is. These are the national figures already
# averaged over bettors (that is, weighted by p_bettor across age and sex), so
# no census counts by age and sex are needed.
NATIONAL_SHARE = {"heavy": 0.23, "weekly": 0.39,          # Decision 3
                  "monthly": 0.20, "occasional": 0.18}
NATIONAL_PARLAY_SHARE = 0.314                             # Decision 6
INCOME_MEDIAN = 74_852                                    # Decision 8
INCOME_SIGMA = 0.658                                      # Decision 8


def top_share(values: np.ndarray, rank_by: np.ndarray, fraction: float):
    """Share of sum(values) held by the top `fraction` of bettors by rank_by."""
    k = round(fraction * len(values))
    top = np.argsort(-rank_by, kind="stable")[:k]
    return values[top].sum() / values.sum()


def national_run(params: pd.DataFrame, n_bettors: int = N_BETTORS,
                 seed: int = SEED):
    """One row per bettor-year: loss (negative = won), handle, n_bets."""
    rng = np.random.default_rng(seed)
    tables = []
    for start in range(0, n_bettors, CHUNK):
        size = min(CHUNK, n_bettors - start)
        for seg in params.itertuples(index=False):
            n = round(size * NATIONAL_SHARE[seg.segment])
            income = rng.lognormal(np.log(INCOME_MEDIAN), INCOME_SIGMA, n)
            # Same stake rule as the engine. base_stake is one value per bettor
            # here because each bettor has their own income.
            base_stake = seg.base_frac * income * seg.stake_mult
            results, handle, n_bets = simulate_bettor_years(
                seg.bets_per_year, base_stake, NATIONAL_PARLAY_SHARE, rng, n)
            tables.append(pd.DataFrame(
                {"loss": -results, "handle": handle, "n_bets": n_bets}))
    return pd.concat(tables, ignore_index=True)


def run_checks(pop: pd.DataFrame):
    """V1 to V5 with the pass bands from Q2_DECISIONS.md."""
    loss = pop["loss"].to_numpy()
    handle = pop["handle"].to_numpy()
    n_bets = pop["n_bets"].to_numpy()
    # "Losses" are net: winners offset losers, as in an operator's revenue.
    v1 = 1 - top_share(loss, handle, 1 / 3)     # least active 2/3 by handle
    v2 = top_share(loss, n_bets, 0.061)         # most bets
    v3 = top_share(handle, handle, 0.043)       # biggest handle
    # V4 ranks by loss: the literal reading of "top 1% share of losses".
    v4 = top_share(loss, loss, 0.01)
    # V5's source is one month of online casino play. We compare a year of
    # sports bets, so it is only a loose ceiling.
    v5 = top_share(handle, handle, 0.20)
    rows = [
        ("V1 least active 2/3, share of losses", v1, "2.7%",
         "1.35% to 5.4%", 0.0135 <= v1 <= 0.054),
        ("V2 top 6.1% by bets, share of losses", v2, "51.3%",
         "35% to 65%", 0.35 <= v2 <= 0.65),
        ("V3 top 4.3% by handle, share of handle", v3, "58-66%",
         "50% to 75%", 0.50 <= v3 <= 0.75),
        ("V4 top 1%, share of losses", v4, "36.4%", "at least 30%", v4 >= 0.30),
        ("V5 top 20% by handle, share of handle", v5, "95%",
         "below 95%", v5 < 0.95),
    ]
    return pd.DataFrame(rows, columns=["check", "model", "target", "band", "passed"])


def main(n_bettors: int = N_BETTORS):
    """Run the national simulation and print the checks."""
    params = pd.read_csv(input_path("q2_params.csv"))
    pop = national_run(params, n_bettors)
    checks = run_checks(pop)
    for row in checks.itertuples(index=False):
        print(f"{'PASS' if row.passed else 'FAIL'}  {row.check:42s}"
              f"model {row.model:6.1%}   target {row.target:7s} band {row.band}")
    # C1: set by construction, so these are sanity checks and not validation.
    print(f"\nC1 (by construction, not validation), {len(pop):,} bettor-years")
    print(f"  hold          {pop.loss.sum() / pop.handle.sum():.2%}  (10.06%)")
    print(f"  average loss  ${pop.loss.mean():,.0f}  ($719)")
    print(f"  average bet   ${pop.handle.sum() / pop.n_bets.sum():,.2f}  (about $42)")
    print(f"  mean bets     {pop.n_bets.mean():.0f}  (about 170)")
    print(f"Finish the year up: {(pop.loss < 0).mean():.1%}")
    return checks


# ---------------------------------------------------------------- tests

def test_top_share():
    values = np.array([1.0, 2.0, 3.0, 4.0])
    assert top_share(values, values, 0.25) == 0.4       # 4 / 10
    # Ranked by something else: the top half is the first two entries.
    assert top_share(values, np.array([9, 8, 1, 0]), 0.5) == 0.3


def _toy_params():
    return pd.DataFrame({"segment": list(NATIONAL_SHARE),
                         "bets_per_year": [510, 119, 29, 3],
                         "stake_mult": [1.5, 1.0, 1.0, 1.0],
                         "base_frac": [3.36e-4] * 4})


def test_national_run():
    pop = national_run(_toy_params(), 20_000)
    assert len(pop) == 20_000
    # 0.23*510 + 0.39*119 + 0.20*29 + 0.18*3 = 170.05 bets.
    assert abs(pop.n_bets.mean() - 170.05) < 8
    # Expected average loss: 3.36e-4 * 92,900 * 228.7 * 0.1006 = $718.
    assert abs(pop.loss.mean() - 718) < 100


def test_run_checks():
    # 1000 identical bettors, so every top x% holds exactly x% of the total.
    pop = pd.DataFrame({"loss": [10.0] * 1000, "handle": [100.0] * 1000,
                        "n_bets": [5] * 1000})
    checks = run_checks(pop)
    assert np.allclose(checks.model, [0.667, 0.061, 0.043, 0.01, 0.20], atol=0.001)
    assert list(checks.passed) == [False, False, False, False, True]


def test_main():
    assert len(main(2000)) == 5


if __name__ == "__main__":
    main()
