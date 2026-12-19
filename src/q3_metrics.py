# Owner: Anirudh | items 3.1 to 3.5 | writes data/out/q3_metrics.csv and figures/
"""Q3: what simulated betting losses mean for each persona.

Run:  python src/q3_metrics.py     (tests run first, then the CSV and figures)

Reads only the real files in data/out/, never the stubs, so made-up numbers can't
reach the paper. If one is missing or in the old format, it stops and says which.
The exception is q2_sims.csv: until the engine's new-format file is there, the same
simulation (TASKS.md item 2.4) is run here on the real personas and betting settings.

Metrics written (label, segment, metric, value):
  expected_loss         average yearly loss per bettor, $ (positive = money lost)
  pct_of_di             3.1 expected_loss as a % of disposable income
  p_debt                3.2 share (0 to 1) of simulated years with loss > disposable income
  lost_wealth_40y       3.3 $ they'd have after 40 years of investing expected_loss instead
  pct_of_entertainment  3.4 expected_loss as a % of BLS entertainment spending for their age
  loss_per_person       expected yearly loss per person in the group, bettors or not, $
  kid_added_loss_wNN    3.5 extra yearly loss, $, when a teen picks NN% of a parent's bets
  kid_added_pct_di_wNN  3.5 the same, as a % of disposable income
Segment "all" is the average bettor: segments weighted by the persona's own mix
(share_heavy, share_weekly, ... in q2_participation.csv).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from constants import SEED

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "out"
BLS_FILE = ROOT / "data" / "raw" / "bls_ce_age_2025.csv"
FIG_DIR = ROOT / "figures"

# 3.3: 5% is a cautious real (after-inflation) return; the S&P 500 averaged about 7%
# real over 1928-2024 (model_inputs.csv). Real, so results are in today's dollars.
REAL_RETURN = 0.05
YEARS = 40                      # roughly a full career, starting in the mid 20s

SEGMENTS = ["occasional", "monthly", "weekly", "heavy"]

# 3.5, from docs/Q2_DECISIONS.md decisions 7 and 9.
STRAIGHT_EDGE = 0.0516          # house edge per $1 on a straight bet
PARLAY_EDGE = 0.2077            # house edge per $1 on a 5-leg parlay
KID_PARLAY_SHARE = 0.357        # a teen bets like an 18-34 man
KID_WEIGHTS = [0.25, 0.50, 0.75, 1.00]   # w: share of the parent's bets the teen picks

# Stand-in simulation, all from docs/Q2_DECISIONS.md decisions 7 and 11.
N_SIMS = 10_000
P_STRAIGHT, STRAIGHT_PROFIT = 0.4968, 100 / 110      # -110 odds
P_PARLAY, PARLAY_PROFIT = 1 / 32, 24.38              # 5 legs, each a coin flip at -110
SIGMA_STAKE, SIGMA_ACTIVITY = 1.0, 1.1               # spread between bettors

# Columns each input must have (the contract in TASKS.md).
INPUTS = {
    "q1_personas.csv": ["label", "age", "salary", "kids", "disposable"],
    "q2_participation.csv": ["label", "p_bettor", "parlay_share"] + [f"share_{s}" for s in SEGMENTS],
    "q2_params.csv": ["segment", "bets_per_year", "stake_mult", "base_frac"],
}
SIMS_COLUMNS = ["label", "segment", "sim_id", "yearly_result", "handle", "n_bets"]


# ---------- Metrics ----------

def expected_loss(results):
    """Average yearly loss. yearly_result is profit, so a loss is its negative.
    Winning years stay in: dropping them would overstate what betting costs."""
    return -float(np.mean(results))


def pct_of(loss, base):
    """Loss as a % of base. Undefined (NaN) if base <= 0, e.g. no disposable income."""
    return 100 * loss / base if base > 0 else float("nan")


def p_debt(results, disposable):
    """3.2: share of simulated years where the loss is more than disposable income.
    If disposable income is already negative, this counts years that end in the red
    after betting, so most of that risk is there before any bet is placed.
    Assumes no savings to fall back on, so this is "spent more than they had that
    year", not bankruptcy. Breaking exactly even does not count as debt."""
    return float(np.mean(-np.asarray(results) > disposable))


def future_value(yearly, r=REAL_RETURN, n=YEARS):
    """3.3: FV = L x ((1 + r)^n - 1) / r, investing L at the end of every year.
    Assumes the loss stays the same (in real dollars) every year."""
    return yearly * n if r == 0 else yearly * ((1 + r) ** n - 1) / r


def bls_age_group(age):
    """BLS column for an age. Uses the 65-74 / 75+ split, not the broad 65+ column."""
    if age < 25:
        return "Under 25 years"
    for low in (25, 35, 45, 55, 65):
        if age < low + 10:
            return f"{low}-{low + 9} years"
    return "75 years and older"


def weighted_average(values, shares):
    """Average over segments, weighting each by its share of this persona's bettors.
    Divides by the total share because the rounded shares may not sum to exactly 1."""
    return sum(values[s] * shares[s] for s in shares) / sum(shares.values())


def loss_per_person(p_bettor, loss_per_bettor):
    """Non-bettors lose 0, so the group average is P(bettor) x loss per bettor."""
    return p_bettor * loss_per_bettor


def edge(parlay_share):
    """Average house edge per $1 bet, for a given share of bets that are parlays."""
    return parlay_share * PARLAY_EDGE + (1 - parlay_share) * STRAIGHT_EDGE


def kid_added_loss(w, parent_loss, parent_parlay_share):
    """3.5: extra yearly loss when a teen picks a share w of the parent's bets.
    The money, number of bets and stakes stay the parent's, so only the edge changes
    and the expected loss grows in proportion to it. Uses expected values rather than
    a new simulation, so there is no random noise in the comparison."""
    mixed = (1 - w) * parent_parlay_share + w * KID_PARLAY_SHARE
    return parent_loss * (edge(mixed) / edge(parent_parlay_share) - 1)


def is_teen_parent(age, kids):
    """The parent persona for 3.5: TASKS.md defines it as aged 45-54 with kids.
    q1_personas.csv has no kids' ages, so this is how we pick parents of teens."""
    return 45 <= age <= 54 and kids > 0


def compute_metrics(personas, participation, sims, entertainment):
    """Return the q3_metrics table. entertainment maps BLS age column -> $ per year."""
    people = personas.set_index("label")
    betting = participation.set_index("label")
    labels = list(people.index)
    for name, found in [("q2_participation.csv", betting.index), ("q2_sims.csv", sims["label"])]:
        if set(found) != set(labels):
            raise ValueError(f"{name} and q1_personas.csv have different personas: "
                             f"{sorted(set(found) ^ set(labels))}")
    rows = []

    def add(label, segment, metric, value):
        if not np.isnan(value):
            rows.append((label, segment, metric, value))

    def add_loss_metrics(label, segment, loss, debt):
        person = people.loc[label]
        add(label, segment, "expected_loss", loss)
        add(label, segment, "pct_of_di", pct_of(loss, person["disposable"]))
        add(label, segment, "p_debt", debt)
        add(label, segment, "lost_wealth_40y", future_value(loss))
        add(label, segment, "pct_of_entertainment",
            pct_of(loss, entertainment[bls_age_group(person["age"])]))

    for label in labels:
        person, bets = people.loc[label], betting.loc[label]
        di = person["disposable"]
        mine = sims[sims["label"] == label]
        results = {s: g["yearly_result"].to_numpy() for s, g in mine.groupby("segment")}
        missing = [s for s in SEGMENTS if s not in results]
        if missing:
            raise ValueError(f"q2_sims.csv has no {missing} rows for {label}")
        shares = {s: bets[f"share_{s}"] for s in SEGMENTS}
        if abs(sum(shares.values()) - 1) > 0.01:
            raise ValueError(f"Segment shares for {label} sum to {sum(shares.values()):.3f}, not 1")

        losses = {s: expected_loss(results[s]) for s in SEGMENTS}
        debts = {s: p_debt(results[s], di) for s in SEGMENTS}
        for s in SEGMENTS:
            add_loss_metrics(label, s, losses[s], debts[s])
        # Weighting works for probabilities too: P(debt) = sum of share x P(debt | segment)
        average = weighted_average(losses, shares)
        add_loss_metrics(label, "all", average, weighted_average(debts, shares))
        add(label, "all", "loss_per_person", loss_per_person(bets["p_bettor"], average))

        if is_teen_parent(person["age"], person["kids"]):
            for w in KID_WEIGHTS:
                extra = kid_added_loss(w, average, bets["parlay_share"])
                add(label, "all", f"kid_added_loss_w{w * 100:.0f}", extra)
                add(label, "all", f"kid_added_pct_di_w{w * 100:.0f}", pct_of(extra, di))

    return pd.DataFrame(rows, columns=["label", "segment", "metric", "value"])


# ---------- Stand-in for q2_sims.csv ----------

def mean_one_lognormal(sigma, n, rng):
    """Lognormal draws with mean 1, so the spread doesn't change the average bettor."""
    return np.exp(rng.normal(-sigma ** 2 / 2, sigma, n))


def simulate_years(bets_per_year, base_stake, parlay_share, rng, n=N_SIMS):
    """(yearly result, handle, number of bets) for n bettor-years.
    Each bettor has their own stake and activity level, drawn once for the year. The
    stake is the same for every bet in a year, so only the number of wins matters, and
    binomial win counts give exactly the same distribution as going bet by bet."""
    stake = base_stake * mean_one_lognormal(SIGMA_STAKE, n, rng)
    bets = rng.poisson(bets_per_year * mean_one_lognormal(SIGMA_ACTIVITY, n, rng))
    parlays = rng.binomial(bets, parlay_share)
    straights = bets - parlays
    straight_wins = rng.binomial(straights, P_STRAIGHT)
    parlay_wins = rng.binomial(parlays, P_PARLAY)
    profit = (straight_wins * STRAIGHT_PROFIT - (straights - straight_wins)
              + parlay_wins * PARLAY_PROFIT - (parlays - parlay_wins))
    return stake * profit, stake * bets, bets


def simulate_all(personas, participation, params):
    """Every persona x segment. Stake = base_frac x household income x stake_mult x L."""
    parlay_share = participation.set_index("label")["parlay_share"]
    rng = np.random.default_rng(SEED)
    tables = []
    for person in personas.itertuples():
        for seg in params.itertuples():
            result, handle, bets = simulate_years(
                seg.bets_per_year, seg.base_frac * person.salary * seg.stake_mult,
                parlay_share[person.label], rng)
            tables.append(pd.DataFrame({
                "label": person.label, "segment": seg.segment, "sim_id": np.arange(1, N_SIMS + 1),
                "yearly_result": result, "handle": handle, "n_bets": bets}))
    return pd.concat(tables, ignore_index=True)


# ---------- Figures ----------

INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
# One hue, light to dark, because the segments are ordered by how much they bet.
SEGMENT_COLORS = dict(zip(SEGMENTS, ["#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]))
KID_COLORS = dict(zip(KID_WEIGHTS, SEGMENT_COLORS.values()))


def dollars(v):
    return f"-${-v:,.0f}" if round(v) < 0 else f"${abs(v):,.0f}"


def percent(v):
    return f"{v:,.1f}%"


def bar_chart(table, colors, names, title, subtitle, fmt, filename, ref=None, note=""):
    """Horizontal bars: one group per persona (row), one bar per column of table."""
    cols = [c for c in colors if c in table.columns]
    step = 0.8 / len(cols) if len(cols) > 1 else 0.5
    fig, ax = plt.subplots(figsize=(9, 1.6 + len(table) * max(0.28 * len(cols) + 0.2, 0.55)),
                           layout="constrained")
    for i, col in enumerate(cols):
        values = table[col]
        y = np.arange(len(table)) + (i - (len(cols) - 1) / 2) * step
        ax.barh(y, values, height=step * 0.88, color=colors[col], label=names[col], zorder=2)
        for yy, v in zip(y, values):
            if not np.isnan(v):
                ax.annotate(fmt(v), (max(v, 0), yy), xytext=(4, 0), textcoords="offset points",
                            va="center", fontsize=9, color=INK, zorder=3,
                            bbox=dict(facecolor="white", edgecolor="none", pad=0.8))
    if ref is not None:
        ax.axvline(ref[0], color=MUTED, lw=1, ls="--", zorder=1)
        ax.annotate(ref[1], (ref[0], 1), xycoords=("data", "axes fraction"), xytext=(4, 2),
                    textcoords="offset points", fontsize=8, color=MUTED)
    ax.set_yticks(np.arange(len(table)), table.index, color=INK)
    ax.invert_yaxis()
    ax.margins(x=0.12)
    if not (table[cols].to_numpy() < 0).any():
        ax.set_xlim(left=0)
    if not np.nanmax(np.abs(table[cols].to_numpy())) > 0:
        ax.set_xlim(0, 1)                   # every value is 0: keep a sane axis
    ax.xaxis.set_major_formatter(lambda v, _: dollars(v) if fmt is dollars else f"{v:g}%")
    ax.tick_params(length=0, labelcolor=MUTED, axis="x")
    ax.tick_params(length=0, axis="y")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "bottom"]].set_visible(False)
    ax.spines["left"].set_color(AXIS)
    fig.suptitle(title, x=0.01, ha="left", fontsize=13, fontweight="bold", color=INK)
    ax.set_title(subtitle, loc="left", fontsize=9.5, color=MUTED, pad=16)
    if note:
        ax.set_xlabel(note, loc="left", fontsize=8.5, color=MUTED, labelpad=10, linespacing=1.4)
        ax.xaxis.label.set_horizontalalignment("left")
    if len(cols) > 1:
        fig.legend(loc="outside lower left", ncols=len(cols), frameon=False, fontsize=9)
    fig.savefig(FIG_DIR / filename, dpi=200, facecolor="white")
    plt.close(fig)


def make_figures(metrics, no_di):
    """no_di: personas whose disposable income is zero or negative before any betting."""
    who = " and ".join(no_di)
    def wide(metric):
        t = metrics[metrics["metric"] == metric].pivot(index="label", columns="segment", values="value")
        return t.reindex(metrics["label"].unique()).dropna(how="all")

    names = {s: f"{s.capitalize()} bettor" for s in SEGMENTS}
    bar_chart(wide("pct_of_di"), SEGMENT_COLORS, names,
              "Share of disposable income lost to betting",
              "Average yearly loss as % of disposable income, bettors only", percent,
              "q3_1_loss_pct_of_income.png",
              note=f"Not shown: {who}.\nNo disposable income even before betting, so there is "
                   "no percentage to take." if no_di else "")
    bar_chart(wide("p_debt") * 100, SEGMENT_COLORS, names,
              "Chance that betting losses exceed a year's disposable income",
              "% of simulated years", percent, "q3_2_debt_risk.png",
              note=f"{who}:\nalready short of money before betting, so most of this risk is not "
                   "caused by betting." if no_di else "")
    bar_chart(wide("lost_wealth_40y"), SEGMENT_COLORS, names,
              f"Wealth given up over {YEARS} years of betting",
              f"Value of average yearly losses if invested instead, {REAL_RETURN:.0%} real return, "
              "today's dollars", dollars, "q3_3_lost_wealth.png")
    bar_chart(wide("pct_of_entertainment"), SEGMENT_COLORS, names,
              "Betting losses compared with a typical entertainment budget",
              "Average yearly loss as % of average household entertainment spending at that age "
              "(BLS, 2025)", percent, "q3_4_loss_vs_entertainment.png",
              ref=(100, "entire entertainment budget"))
    bar_chart(wide("loss_per_person"), {"all": "#257de0"}, {"all": ""},
              "Expected betting loss per person in each group",
              "Chance of being a bettor x average yearly loss per bettor; includes non-bettors",
              dollars, "q3_loss_per_person.png")

    kid = metrics[metrics["metric"].str.startswith("kid_added_loss_w")]
    if not kid.empty:
        table = kid.assign(w=kid["metric"].str.extract(r"w(\d+)$")[0].astype(int) / 100)
        bar_chart(table.pivot(index="label", columns="w", values="value"), KID_COLORS,
                  {w: f"Teen picks {w:.0%} of bets" for w in KID_WEIGHTS},
                  "Extra yearly loss when a teen picks a parent's bets",
                  "Added expected loss vs. the parent picking every bet; same money and number of bets",
                  dollars, "q3_5_kid_on_parent.png")


# ---------- Tests (expected values worked by hand) ----------

def run_tests():
    def close(a, b):
        assert abs(a - b) < 1e-6, f"got {a}, expected {b}"

    close(expected_loss([-300, 100]), 100)              # (300 - 100) / 2
    close(pct_of(50, 1000), 5)
    assert np.isnan(pct_of(50, 0))
    close(p_debt([-1001, -1000, 500, -2000], 1000), 0.5)    # exactly 1000 doesn't count
    close(future_value(100, r=0.10, n=3), 331)          # 121 + 110 + 100
    close(future_value(100, r=0, n=3), 300)
    assert abs(future_value(1) - 120.79977) < 1e-4      # standard annuity table, 5%, 40 years
    for age, group in [(24, "Under 25 years"), (25, "25-34 years"), (45, "45-54 years"),
                       (74, "65-74 years"), (75, "75 years and older")]:
        assert bls_age_group(age) == group
    close(weighted_average({"a": 100, "b": 200}, {"a": 0.75, "b": 0.25}), 125)
    close(loss_per_person(0.4, 125), 50)
    close(edge(0), 0.0516)
    close(edge(0.5), 0.12965)                           # halfway between 0.0516 and 0.2077
    # Q2_DECISIONS.md: 19.3% parlays -> edge 8.17%, up 16% at w = 0.5 and 31% at w = 1
    assert round(kid_added_loss(0.5, 100, 0.193)) == 16
    assert round(kid_added_loss(1.0, 100, 0.193)) == 31
    assert is_teen_parent(50, 2) and not is_teen_parent(50, 0) and not is_teen_parent(34, 2)
    assert dollars(-1234) == "-$1,234" and percent(5) == "5.0%"

    # The whole table, on one made-up parent: DI 1000, 40% bet, $500 entertainment
    sims = pd.DataFrame({"label": "P", "segment": [s for s in SEGMENTS for _ in range(2)],
                         "yearly_result": [0, 0, 0, 0, -150, -50, -1500, 1100]})
    people = pd.DataFrame({"label": ["P"], "age": [50], "kids": [2], "disposable": [1000]})
    mix = pd.DataFrame({"label": ["P"], "p_bettor": [0.4], "share_occasional": [0.1],
                        "share_monthly": [0.15], "share_weekly": [0.5], "share_heavy": [0.25],
                        "parlay_share": [0.0]})
    m = compute_metrics(people, mix, sims, {"45-54 years": 500})
    m = m.set_index(["segment", "metric"])["value"]
    close(m["weekly", "pct_of_di"], 10)                 # loses 100 of 1000
    close(m["weekly", "pct_of_entertainment"], 20)      # 100 of 500
    close(m["heavy", "p_debt"], 0.5)                    # 1500 > 1000, other year a win
    close(m["all", "expected_loss"], 100)               # 0.5 x 100 + 0.25 x 200
    close(m["all", "p_debt"], 0.125)                    # 0.25 x 0.5
    close(m["all", "loss_per_person"], 40)              # 0.4 x 100
    # edge goes 0.0516 -> 0.0516 + 0.357 x 0.1561 = 0.1073277, so 100 -> 207.9994
    assert abs(m["all", "kid_added_loss_w100"] - 107.9994) < 1e-4

    rng = np.random.default_rng(SEED)
    assert abs(mean_one_lognormal(1.0, 1_000_000, rng).mean() - 1) < 0.01
    # Expected result = -(bets x stake x edge): 100 x $10 x 0.0516 = $51.6, and x 0.2077 = $207.7
    for share, loss, tol in [(0.0, 51.6, 3), (1.0, 207.7, 10)]:
        result, handle, bets = simulate_years(100, 10, share, rng, n=1_000_000)
        assert abs(-result.mean() - loss) < tol, f"got {-result.mean()}, expected {loss}"
        assert abs(handle.mean() - 1000) < 20 and abs(bets.mean() - 100) < 1
    print("Tests: all pass")


# ---------- Main ----------

def load_inputs():
    """Read the real inputs from data/out/, or stop and list everything that's wrong."""
    tables, problems = [], []
    for name, columns in INPUTS.items():
        path = OUT_DIR / name
        if not path.exists():
            problems.append(f"{name}: not in data/out/ yet")
            continue
        table = pd.read_csv(path)
        missing = [c for c in columns if c not in table.columns]
        if missing:
            problems.append(f"{name}: old format, missing {', '.join(missing)}")
        tables.append(table)
    if problems:
        raise SystemExit("Can't run yet:\n  " + "\n  ".join(problems) +
                         "\nRun git pull once the owners have pushed, then try again.")
    return tables


def load_sims(personas, participation, params):
    """The engine's q2_sims.csv if it's in the new format, else the stand-in simulation."""
    path = OUT_DIR / "q2_sims.csv"
    if path.exists() and set(SIMS_COLUMNS) <= set(pd.read_csv(path, nrows=0).columns):
        print("Simulations: data/out/q2_sims.csv")
        return pd.read_csv(path)
    print("Simulations: run here from Avik's design (q2_sims.csv is missing or old format)")
    return simulate_all(personas, participation, params)


def main():
    run_tests()
    personas, participation, params = load_inputs()
    sims = load_sims(personas, participation, params)
    entertainment = pd.read_csv(BLS_FILE).set_index("item").loc["Entertainment"].astype(float)
    metrics = compute_metrics(personas, participation, sims, entertainment)
    metrics.round(4).to_csv(OUT_DIR / "q3_metrics.csv", index=False)
    no_di = personas.loc[personas["disposable"] <= 0, "label"].tolist()
    make_figures(metrics, no_di)

    print(metrics.pivot(index=["label", "segment"], columns="metric", values="value")
          .round(2).to_string())
    if no_di:
        print(f"No % of disposable income for {no_di}: they have none to begin with")
    if not metrics["metric"].str.startswith("kid_").any():
        print("3.5 skipped: no persona aged 45-54 with kids in q1_personas.csv")


if __name__ == "__main__":
    main()
