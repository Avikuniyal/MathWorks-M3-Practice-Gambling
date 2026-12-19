# Owner: Vicky | item 2.4 (+ 2.8 runs) | writes data/out/q2_sims.csv
"""Item 2.4: Monte Carlo betting engine.

For every persona x segment, simulate 10,000 years of betting, bet by bet.
yearly_result is the net dollars won (+) or lost (-) in one simulated year.

    python src/q2_engine.py          run and write data/out/q2_sims.csv
    python src/q2_engine.py --test   run the tests
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from constants import SEED, STRAIGHT_EDGE

ROOT = Path(__file__).resolve().parents[1]
N_SIMS = 10_000

# -110 line: risk $110 to win $100, so a $1 straight bet profits 100/110.
STRAIGHT_PAYOUT = 100 / 110
# Every leg (and every straight bet) is a fair coin flip. The house edge comes
# only from the payout: 1 - 0.5 * (1 + 100/110) = 4.55%.
LEG_WIN_PROB = 0.5
# Segment added by item 2.8. The child stakes a parent's money, so it only
# makes sense for personas with kids.
KID_SEGMENT = "kid_on_parent"


def draw_legs(n_bets: int, avg_legs: float, rng: np.random.Generator):
    """Number of legs for each of n_bets parlays, averaging avg_legs."""
    # Legs must be whole numbers, so mix floor and ceil: avg_legs = 5.8 means
    # 6 legs 80% of the time and 5 legs 20% of the time.
    low = int(np.floor(avg_legs))
    return low + (rng.random(n_bets) < avg_legs - low)


def bet_profits(n_bets: int, parlay_share: float, avg_legs: float,
                rng: np.random.Generator):
    """Profit per $1 staked for each of n_bets independent bets."""
    # Each bet is a parlay with probability parlay_share, else a straight bet.
    # A straight bet is treated as a parlay with one leg: same odds and payout.
    legs = np.ones(n_bets, dtype=int)
    is_parlay = rng.random(n_bets) < parlay_share
    legs[is_parlay] = draw_legs(is_parlay.sum(), avg_legs, rng)
    # All n legs must win (p = 0.5^n). Profit is (1 + 100/110)^n - 1, the usual
    # parlay payout with legs assumed independent. Otherwise the $1 is lost.
    won = rng.random(n_bets) < LEG_WIN_PROB ** legs
    return np.where(won, (1 + STRAIGHT_PAYOUT) ** legs - 1, -1.0)


def simulate_years(bets_per_year: float, stake: float, parlay_share: float,
                   avg_legs: float, rng: np.random.Generator, n_sims: int = N_SIMS):
    """Net result in dollars for each of n_sims simulated years."""
    # Poisson: bets arrive independently at a steady average rate, so the count
    # varies from year to year around bets_per_year.
    counts = rng.poisson(bets_per_year, n_sims)
    profits = bet_profits(counts.sum(), parlay_share, avg_legs, rng)
    year_of_bet = np.repeat(np.arange(n_sims), counts)
    # Flat stake: the same amount every bet, with no chasing losses and no
    # stopping when money runs out. A year's loss can therefore exceed
    # disposable income, which is what the debt-risk metric (3.2) counts.
    return stake * np.bincount(year_of_bet, weights=profits, minlength=n_sims)


def simulate_all(personas: pd.DataFrame, params: pd.DataFrame,
                 n_sims: int = N_SIMS, seed: int = SEED):
    """q2_sims table: every persona x segment, n_sims rows each."""
    tables = []
    for i, persona in enumerate(personas.itertuples(index=False)):
        for j, seg in enumerate(params.itertuples(index=False)):
            if seg.segment == KID_SEGMENT and persona.kids == 0:
                continue
            # One random stream per cell, so adding a segment at the end of
            # q2_params.csv does not change the other cells' results.
            rng = np.random.default_rng([seed, i, j])
            # Stake scales with disposable income. Someone with none (or
            # negative) is assumed to stake nothing, not a negative amount.
            stake = seg.stake_frac_of_di * max(persona.disposable, 0)
            results = simulate_years(seg.bets_per_year, stake, seg.parlay_share,
                                     seg.avg_legs, rng, n_sims)
            tables.append(pd.DataFrame({
                "label": persona.label,
                "segment": seg.segment,
                "sim_id": np.arange(1, n_sims + 1),
                # Round to cents. Adding 0.0 turns -0.0 into 0.0.
                "yearly_result": results.round(2) + 0.0,
            }))
    return pd.concat(tables, ignore_index=True)


def input_path(name: str, root: Path = ROOT):
    """data/out/<name> if it exists, otherwise the stub."""
    real = root / "data" / "out" / name
    return real if real.exists() else root / "data" / "stubs" / name


def main(root: Path = ROOT, n_sims: int = N_SIMS):
    """Read personas and params, simulate, write data/out/q2_sims.csv."""
    personas_file = input_path("q1_personas.csv", root)
    params_file = input_path("q2_params.csv", root)
    sims = simulate_all(pd.read_csv(personas_file), pd.read_csv(params_file), n_sims)
    out_file = root / "data" / "out" / "q2_sims.csv"
    sims.to_csv(out_file, index=False)
    # Print the sources so nobody mistakes a stub run for the real one.
    print(f"personas: {personas_file.relative_to(root)}")
    print(f"params:   {params_file.relative_to(root)}")
    print(f"wrote {len(sims):,} rows to {out_file.relative_to(root)}")
    print(sims.groupby(["label", "segment"], sort=False)["yearly_result"]
          .mean().round(2).to_string())


# ---------------------------------------------------------------- tests

def test_draw_legs():
    rng = np.random.default_rng(SEED)
    assert set(draw_legs(1000, 3, rng)) == {3}
    mixed = draw_legs(100_000, 5.8, rng)
    assert set(mixed) == {5, 6}
    assert abs(mixed.mean() - 5.8) < 0.01


def test_straight_bet_expected_profit():
    profits = bet_profits(1_000_000, 0.0, 3, np.random.default_rng(SEED))
    # 0.5 * 100/110 - 0.5 = -1/22 = -0.04545
    assert abs(profits.mean() - (-0.0455)) < 0.004
    assert abs(-profits.mean() - STRAIGHT_EDGE) < 0.004


def test_parlay_expected_profit():
    profits = bet_profits(1_000_000, 1.0, 3, np.random.default_rng(SEED))
    # 0.9545^3 - 1 = -0.130
    assert abs(profits.mean() - (-0.130)) < 0.01
    # Three legs pay (21/11)^3 - 1 = 9261/1331 - 1 = 5.958 per $1.
    assert np.allclose(np.unique(profits), [-1.0, 5.958], atol=0.001)


def test_simulate_years():
    rng = np.random.default_rng(SEED)
    results = simulate_years(100, 10.0, 0.0, 3, rng, n_sims=20_000)
    assert len(results) == 20_000
    # 100 bets * $10 * -1/22 = -$45.45. Standard error of the mean is about $0.67.
    assert abs(results.mean() - (-45.45)) < 3
    assert np.all(simulate_years(0, 10.0, 0.3, 3, rng, n_sims=5) == 0)


def _toy_inputs():
    personas = pd.DataFrame({"label": ["no kids", "parent"], "kids": [0, 2],
                             "disposable": [1000, -500]})
    params = pd.DataFrame({"segment": ["casual", KID_SEGMENT],
                           "bets_per_year": [10, 10],
                           "stake_frac_of_di": [0.01, 0.01],
                           "parlay_share": [0.0, 0.0], "avg_legs": [3, 3]})
    return personas, params


def test_simulate_all():
    sims = simulate_all(*_toy_inputs(), n_sims=50)
    assert list(sims.columns) == ["label", "segment", "sim_id", "yearly_result"]
    # 2 personas x casual, plus the kid segment for the parent only = 3 cells.
    assert len(sims) == 150
    assert KID_SEGMENT not in set(sims[sims.label == "no kids"].segment)
    # Negative disposable income means a $0 stake.
    assert (sims[sims.label == "parent"].yearly_result == 0).all()
    # Stake is 0.01 * 1000 = $10, so every result is a multiple of $10/11:
    # a win is +100/11 and a loss is -110/11.
    elevenths = sims[sims.label == "no kids"].yearly_result * 11 / 10
    assert np.allclose(elevenths, elevenths.round(), atol=0.01)
    assert sims.equals(simulate_all(*_toy_inputs(), n_sims=50))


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
        personas, params = _toy_inputs()
        personas.to_csv(root / "data" / "stubs" / "q1_personas.csv", index=False)
        params.to_csv(root / "data" / "stubs" / "q2_params.csv", index=False)
        main(root, n_sims=4)
        # 3 cells x 4 years
        assert len(pd.read_csv(root / "data" / "out" / "q2_sims.csv")) == 12


if __name__ == "__main__":
    if "--test" in sys.argv:
        for name, test in list(globals().items()):
            if name.startswith("test_"):
                test()
                print(f"ok  {name}")
    else:
        main()
