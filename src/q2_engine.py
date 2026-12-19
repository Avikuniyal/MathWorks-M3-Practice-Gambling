# Owner: Vicky | item 2.4 (+ 2.8 runs) | writes data/out/q2_sims.csv
"""Items 2.4 and 2.8: Monte Carlo betting engine (docs/Q2_DECISIONS.md).

For every persona x segment, simulate 10,000 bettor-years, bet by bet.
yearly_result is the net dollars won (+) or lost (-), handle is the total
dollars staked and n_bets is the number of bets in that year.

The parent persona also gets one run per kid fraction w (item 2.8), with
segment names like heavy_kid_w0.25. w = 0 is the plain "heavy" row.

    python src/q2_engine.py                   run and write data/out/q2_sims.csv
    python -m pytest src/q2_engine.py         run the tests
    python src/q2_engine.py --test            same tests, without pytest
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from constants import SEED

ROOT = Path(__file__).resolve().parents[1]
N_SIMS = 10_000

# -110 line: risk $110 to win $100, so a winning $1 bet profits 100/110.
STRAIGHT_PAYOUT = 100 / 110
# Decision 7: a straight bet wins with p = 0.4968, which reproduces the 5.16%
# non-parlay hold in Illinois 2025. (constants.STRAIGHT_EDGE is the older
# fair-coin figure and is deliberately not used here.)
STRAIGHT_WIN_PROB = 0.4968
# Decision 7: every parlay has 5 legs (the reported median and average), each
# an independent fair coin, so it wins 1/32 of the time.
PARLAY_LEGS = 5
PARLAY_WIN_PROB = 0.5 ** PARLAY_LEGS
# The usual parlay payout: (21/11)^5 - 1 = 24.36 per $1, a 20.75% edge.
PARLAY_PAYOUT = (1 + STRAIGHT_PAYOUT) ** PARLAY_LEGS - 1
# Decision 11: bettors in the same segment differ. Without this spread the
# share of losses coming from the heaviest bettors is unrealistically small.
SIGMA_STAKE = 1.0      # L, the per-bettor stake factor
SIGMA_ACTIVITY = 1.1   # M, the per-bettor activity factor
# Decision 9: teen picks use the 18-34 male parlay share.
KID_PARLAY_SHARE = 0.357
KID_WEIGHTS = [0.25, 0.5, 0.75, 1.0]
# Decision 9 applies to the parent-of-a-teen persona only. The other personas
# with kids are not used, because q1_personas.csv does not give the kids' ages.
PARENT_PREFIX = "Parent of teen"


def lognormal_mean1(sigma: float, size: int, rng: np.random.Generator):
    """Positive random factors that average 1."""
    # A lognormal has mean exp(mu + sigma^2 / 2), so mu = -sigma^2 / 2 gives 1.
    # The spread then changes who loses, not the average loss.
    return rng.lognormal(-sigma ** 2 / 2, sigma, size)


def bet_profits(n_bets: int, parlay_share: float, rng: np.random.Generator):
    """Profit per $1 staked for each of n_bets independent bets."""
    is_parlay = rng.random(n_bets) < parlay_share
    win_prob = np.where(is_parlay, PARLAY_WIN_PROB, STRAIGHT_WIN_PROB)
    payout = np.where(is_parlay, PARLAY_PAYOUT, STRAIGHT_PAYOUT)
    # A losing bet loses the whole $1 stake.
    return np.where(rng.random(n_bets) < win_prob, payout, -1.0)


def simulate_bettor_years(bets_per_year: float, base_stake: float,
                          parlay_share: float, rng: np.random.Generator,
                          n_sims: int = N_SIMS, sigma_stake: float = SIGMA_STAKE,
                          sigma_activity: float = SIGMA_ACTIVITY):
    """Arrays (yearly_result, handle, n_bets), one entry per bettor-year.

    base_stake is the stake per bet before the bettor's own factor L.
    """
    # L and M are drawn once per bettor-year and are independent.
    stakes = base_stake * lognormal_mean1(sigma_stake, n_sims, rng)
    activity = lognormal_mean1(sigma_activity, n_sims, rng)
    # Poisson: bets arrive independently at this bettor's own average rate.
    n_bets = rng.poisson(bets_per_year * activity)
    profits = bet_profits(n_bets.sum(), parlay_share, rng)
    year_of_bet = np.repeat(np.arange(n_sims), n_bets)
    # A bettor stakes the same amount all year: no chasing losses and no
    # stopping when money runs out, so losses can exceed disposable income.
    results = stakes * np.bincount(year_of_bet, weights=profits, minlength=n_sims)
    return results, stakes * n_bets, n_bets


def simulate_all(personas: pd.DataFrame, participation: pd.DataFrame,
                 params: pd.DataFrame, n_sims: int = N_SIMS, seed: int = SEED):
    """q2_sims table: every persona x segment, plus the parent's kid runs."""
    # Each persona's parlay share comes from its age and sex (Decision 6).
    parlay_shares = participation.set_index("label")["parlay_share"]
    tables = []
    for i, persona in enumerate(personas.itertuples(index=False)):
        own_share = parlay_shares.loc[persona.label]  # KeyError if missing
        weights = [0.0]
        if persona.label.startswith(PARENT_PREFIX):
            weights += KID_WEIGHTS
        for j, seg in enumerate(params.itertuples(index=False)):
            # Decision 1: stake scales with household income (salary), not
            # disposable income, which can be zero or negative.
            base_stake = seg.base_frac * persona.salary * seg.stake_mult
            for w in weights:
                # The same random stream for every w: L, M, the bet count and
                # the handle match, so differences come from the picks alone.
                rng = np.random.default_rng([seed, i, j])
                # A fraction w of bets are the teen's picks. Money, frequency
                # and stake stay the parent's.
                share = (1 - w) * own_share + w * KID_PARLAY_SHARE
                results, handle, n_bets = simulate_bettor_years(
                    seg.bets_per_year, base_stake, share, rng, n_sims)
                tables.append(pd.DataFrame({
                    "label": persona.label,
                    "segment": seg.segment if w == 0 else f"{seg.segment}_kid_w{w}",
                    "sim_id": np.arange(1, n_sims + 1),
                    # Round to cents. Adding 0.0 turns -0.0 into 0.0.
                    "yearly_result": results.round(2) + 0.0,
                    "handle": handle.round(2),
                    "n_bets": n_bets,
                }))
    return pd.concat(tables, ignore_index=True)


def input_path(name: str, root: Path = ROOT):
    """data/out/<name> if it exists, otherwise the stub."""
    real = root / "data" / "out" / name
    return real if real.exists() else root / "data" / "stubs" / name


def main(root: Path = ROOT, n_sims: int = N_SIMS):
    """Read the three inputs, simulate, write data/out/q2_sims.csv."""
    files = [input_path(name, root) for name in
             ("q1_personas.csv", "q2_participation.csv", "q2_params.csv")]
    sims = simulate_all(*[pd.read_csv(f) for f in files], n_sims=n_sims)
    out_file = root / "data" / "out" / "q2_sims.csv"
    sims.to_csv(out_file, index=False)
    # Print the sources so nobody mistakes a stub run for the real one.
    for f in files:
        print(f"read {f.relative_to(root)}")
    print(f"wrote {len(sims):,} rows to {out_file.relative_to(root)}")
    print(sims.groupby(["label", "segment"], sort=False)
          [["yearly_result", "handle", "n_bets"]].mean().round(1).to_string())


# ---------------------------------------------------------------- tests

def test_lognormal_mean1():
    draws = lognormal_mean1(1.0, 1_000_000, np.random.default_rng(SEED))
    assert abs(draws.mean() - 1) < 0.01
    # Median is exp(-1/2) = 0.6065.
    assert abs(np.median(draws) - 0.6065) < 0.005
    assert np.all(lognormal_mean1(0, 3, np.random.default_rng(SEED)) == 1)


def test_straight_bet_expected_profit():
    profits = bet_profits(1_000_000, 0.0, np.random.default_rng(SEED))
    # 0.4968 * 21/11 - 1 = -0.0516
    assert abs(profits.mean() - (-0.0516)) < 0.004
    assert np.allclose(np.unique(profits), [-1.0, 0.90909], atol=0.001)


def test_parlay_expected_profit():
    profits = bet_profits(1_000_000, 1.0, np.random.default_rng(SEED))
    # (21/22)^5 - 1 = -0.2075. One standard error is 0.0044.
    assert abs(profits.mean() - (-0.2075)) < 0.015
    assert np.allclose(np.unique(profits), [-1.0, 24.359], atol=0.001)
    # The exact expectation, free of simulation noise.
    assert abs(PARLAY_WIN_PROB * (PARLAY_PAYOUT + 1) - 1 - (-0.2075)) < 0.0001


def test_simulate_bettor_years():
    rng = np.random.default_rng(SEED)
    results, handle, n_bets = simulate_bettor_years(
        100, 10.0, 0.0, rng, n_sims=20_000, sigma_stake=0, sigma_activity=0)
    assert np.allclose(handle, 10 * n_bets)
    assert abs(n_bets.mean() - 100) < 0.5
    # $1000 handle * -0.0516 = -$51.6. Standard error is about $0.67.
    assert abs(results.mean() - (-51.6)) < 3
    # With the spread switched on the average handle is still $1000, but the
    # bet counts vary far more than Poisson alone (standard deviation 10).
    _, handle, n_bets = simulate_bettor_years(100, 10.0, 0.0, rng, n_sims=100_000)
    assert abs(handle.mean() - 1000) < 40
    assert n_bets.std() > 100


def _toy_inputs():
    personas = pd.DataFrame({"label": ["Adult", "Parent of teen X"],
                             "salary": [1000, 2000]})
    participation = pd.DataFrame({"label": ["Parent of teen X", "Adult"],
                                  "parlay_share": [0.2, 0.0]})
    params = pd.DataFrame({"segment": ["heavy"], "bets_per_year": [20],
                           "stake_mult": [1.5], "base_frac": [0.01]})
    return personas, participation, params


def test_simulate_all():
    sims = simulate_all(*_toy_inputs(), n_sims=2000)
    assert list(sims.columns) == ["label", "segment", "sim_id", "yearly_result",
                                  "handle", "n_bets"]
    # Adult: 1 run. Parent: 1 base run + 4 kid runs.
    assert len(sims) == 6 * 2000
    assert set(sims[sims.label == "Adult"].segment) == {"heavy"}
    parent = sims[sims.label == "Parent of teen X"]
    base = parent[parent.segment == "heavy"]
    kid = parent[parent.segment == "heavy_kid_w1.0"]
    # Picks change the results but not the number of bets or the money staked.
    assert np.array_equal(base.n_bets, kid.n_bets)
    assert np.array_equal(base.handle, kid.handle)
    assert not np.array_equal(base.yearly_result, kid.yearly_result)
    # Adult average handle: 0.01 * $1000 * 1.5 = $15 per bet * 20 bets = $300.
    assert abs(sims[sims.label == "Adult"].handle.mean() - 300) < 40
    assert sims.equals(simulate_all(*_toy_inputs(), n_sims=2000))


def test_input_path():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "data" / "out").mkdir(parents=True)
        assert input_path("a.csv", root) == root / "data" / "stubs" / "a.csv"
        (root / "data" / "out" / "a.csv").touch()
        assert input_path("a.csv", root) == root / "data" / "out" / "a.csv"


def test_main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "data" / "out").mkdir(parents=True)
        (root / "data" / "stubs").mkdir()
        names = ["q1_personas.csv", "q2_participation.csv", "q2_params.csv"]
        for name, table in zip(names, _toy_inputs()):
            table.to_csv(root / "data" / "stubs" / name, index=False)
        main(root, n_sims=4)
        # 6 runs x 4 years
        assert len(pd.read_csv(root / "data" / "out" / "q2_sims.csv")) == 24


if __name__ == "__main__":
    if "--test" in sys.argv:
        for name, test in list(globals().items()):
            if name.startswith("test_"):
                test()
                print(f"ok  {name}")
    else:
        main()
