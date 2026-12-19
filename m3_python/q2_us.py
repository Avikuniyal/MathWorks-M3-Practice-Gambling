"""Q2 US: yearly gain/loss from online sports betting.
Core identity (2.1): E[G] = -H * h (expected loss = handle x hold), by linearity of expectation."""
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from scipy.stats import norm
from scipy.optimize import brentq
from config import Q2_DATA, SEED, N_SIMS

pew = pd.read_csv(Q2_DATA + "pew_2025_sports_betting_participation.csv")

# ---- calibration (AGA 2025, Census V2025, Pew 2025) ----
US_ADULTS = 341_784_857 - 72_021_348
PCT_ONLINE = pew.query("measure == 'bet_online_past12m' and group == 'All adults' and survey_year == 2025").pct_of_adults.iloc[0] / 100
N_BETTORS = US_ADULTS * PCT_ONLINE
TOTAL_LOST, HANDLE = 16.96e9, 166.94e9
HOLD = TOTAL_LOST / HANDLE
AVG_LOSS = TOTAL_LOST / N_BETTORS

# ---- 2.3 tiers from Bloomberg Massachusetts: 6.1% of bettors = 51.3% of losses ----
PCT_HEAVY, SHARE_HEAVY = 0.061, 0.513
HEAVY_LOSS = SHARE_HEAVY * TOTAL_LOST / (PCT_HEAVY * N_BETTORS)
CASUAL_LOSS = (1 - SHARE_HEAVY) * TOTAL_LOST / ((1 - PCT_HEAVY) * N_BETTORS)
CASUAL_HANDLE, HEAVY_HANDLE = CASUAL_LOSS / HOLD, HEAVY_LOSS / HOLD

# ---- betting mechanics: -110 odds, p_win set so the house keeps HOLD ----
PAYOUT = 100 / 110
P_WIN = (1 - HOLD) / (1 + PAYOUT)
rng = np.random.default_rng(SEED)

def simulate(handle, size, n_sims=N_SIMS, poisson=False):
    """Yearly result for n_sims bettors betting `handle` in `size` bets at -110."""
    lam = handle / size
    n = rng.poisson(lam, n_sims) if poisson else np.full(n_sims, round(lam))
    w = rng.binomial(n, P_WIN)
    return (w * PAYOUT - (n - w)) * size

def summarize(x):
    return dict(mean=x.mean(), sd=x.std(), worst_5pct=np.quantile(x, .05), median=np.median(x),
                best_5pct=np.quantile(x, .95), pct_ahead=(x > 0).mean() * 100)

SIM_CASUAL = simulate(CASUAL_HANDLE, 50)
SIM_HEAVY = simulate(HEAVY_HANDLE, 250)

# ---- 2.2 expected loss per person by group (Pew online past year) ----
groups = pew.query("measure == 'bet_online_past12m' and survey_year == 2025")[["group", "pct_of_adults"]].copy()
groups["expected_loss_per_person"] = groups.pct_of_adults / 100 * AVG_LOSS

# ---- bet-size sensitivity ----
sens = pd.DataFrame([dict(type=t, bet_size=s, n_bets=round(h / s), **summarize(simulate(h, s)))
                     for t, h, sizes in [("Casual", CASUAL_HANDLE, [10, 25, 50, 100, 200]),
                                         ("Heavy", HEAVY_HANDLE, [50, 100, 250, 500, 1000])] for s in sizes])

# ---- 2.4 Poisson number of bets ----
pois = pd.DataFrame([dict(type="Casual", **summarize(simulate(CASUAL_HANDLE, 50, poisson=True))),
                     dict(type="Heavy", **summarize(simulate(HEAVY_HANDLE, 250, poisson=True)))])

# ---- 2.1 identity check ----
ident = pd.DataFrame(dict(case=["US national (AGA)", "US casual", "US heavy"],
                          handle=[HANDLE, CASUAL_HANDLE, HEAVY_HANDLE],
                          predicted_loss=[HANDLE * HOLD, CASUAL_HANDLE * HOLD, HEAVY_HANDLE * HOLD],
                          actual_or_simulated=[TOTAL_LOST, -SIM_CASUAL.mean(), -SIM_HEAVY.mean()]))

# ---- 2.6 parlays: n-leg EV per dollar = 0.9545^n - 1 ----
STRAIGHT_EDGE = 1 - 0.5 * (1 + PAYOUT)
def parlay_edge(legs): return 1 - (0.5 * (1 + PAYOUT)) ** legs

def simulate_style(handle, size, parlay_share, legs=3, n_sims=N_SIMS):
    n_tot = round(handle / size); n_par = round(n_tot * parlay_share); n_str = n_tot - n_par
    par_pay = (1 + PAYOUT) ** legs - 1
    w_s = rng.binomial(n_str, 0.5, n_sims); w_p = rng.binomial(n_par, 0.5 ** legs, n_sims)
    return (w_s * PAYOUT - (n_str - w_s) + w_p * par_pay - (n_par - w_p)) * size

styles = pd.DataFrame([dict(style=s, parlay_share=x, loss_pct_of_handle=-simulate_style(CASUAL_HANDLE, 50, x).mean() / CASUAL_HANDLE * 100,
                            **summarize(simulate_style(CASUAL_HANDLE, 50, x)))
                       for s, x in [("Low risk: all straight", 0), ("Medium: half 3-leg", .5), ("High risk: all 3-leg", 1)]])
IMPLIED_PARLAY_SHARE = (HOLD - STRAIGHT_EDGE) / (parlay_edge(3) - STRAIGHT_EDGE)

# ---- 2.7 validation: lognormal handle fitted to Massachusetts, tested on UK NatCen ----
top_share = lambda p, s: 1 - norm.cdf(norm.ppf(1 - p) - s)
SIGMA = brentq(lambda s: top_share(0.061, s) - 0.513, 0.1, 5)
valid = pd.DataFrame(dict(check=["Fitted: top 6.1% (MA 51.3%)", "Predicted: top 1% (UK 36.4%)", "Predicted: top 36.4% (UK 79.1%)"],
                          model=[top_share(p, SIGMA) * 100 for p in (0.061, 0.01, 0.364)], observed=[51.3, 36.4, 79.1]))

# ---- 2.8 kids betting on a parent's account (assumption A7; pi and w swept) ----
deleg = pd.DataFrame([dict(pi=round(pi, 3), w=w) for pi in np.arange(0, 0.301, 0.025) for w in np.round(np.arange(0, 1.01, 0.1), 1)])
deleg["edge"] = STRAIGHT_EDGE * (1 - deleg.pi * deleg.w) + parlay_edge(3) * deleg.pi * deleg.w
deleg["extra_loss"] = CASUAL_HANDLE * (deleg.edge - STRAIGHT_EDGE)

def figures():
    step = {"Casual ($50 bets)": 50 * (1 + PAYOUT), "Heavy ($250 bets)": 250 * (1 + PAYOUT)}
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    for ax, (name, sim, col) in zip(axes, [("Casual ($50 bets)", SIM_CASUAL, "#F8766D"), ("Heavy ($250 bets)", SIM_HEAVY, "#00BFC4")]):
        vals, counts = np.unique(np.round(sim, 6), return_counts=True)
        ax.bar(vals, counts, width=step[name], color=col)
        x = np.linspace(sim.min(), sim.max(), 1000)
        ax.plot(x, norm.pdf(x, sim.mean(), sim.std()) * len(sim) * step[name], color="black", lw=1.2)
        ax.axvline(0, ls="--", color="black"); ax.set_title(name, fontsize=11)
        ax.xaxis.set_major_formatter(lambda v, _: f"-${-v:,.0f}" if v < 0 else f"${v:,.0f}"); ax.margins(x=0.08)
        ax.set_xlabel("Yearly gain or loss"); ax.set_ylabel("Number of bettors")
    fig.suptitle("Simulated yearly sports betting results, 10,000 bettors each\n"
                 "Black line: normal distribution with the same mean and standard deviation", fontsize=11)
    fig.tight_layout(); fig.savefig("q2_sim_histogram.png", dpi=150); plt.close(fig)

    piv = deleg.pivot(index="w", columns="pi", values="extra_loss")
    fig, ax = plt.subplots(figsize=(8, 5))
    im = ax.imshow(piv.values, origin="lower", aspect="auto", cmap="Reds",
                   extent=[0, 30, -0.05, 1.05])
    fig.colorbar(im, label="Extra yearly loss ($)")
    ax.set_xlabel("Share of parent's betting placed by the kid, π (%)"); ax.set_ylabel("How much the kid picks, w")
    ax.set_title("Extra yearly loss for a casual bettor-parent when a kid places some bets\n"
                 "Parent bets straight only; kid's picks lean toward 3-leg parlays", fontsize=10)
    fig.tight_layout(); fig.savefig("q2_delegated_betting_heatmap.png", dpi=150); plt.close(fig)

if __name__ == "__main__":
    pd.set_option("display.width", 200)
    print(f"bettors {N_BETTORS:,.0f}  hold {HOLD:.4f}  avg loss ${AVG_LOSS:,.2f}")
    print(f"heavy loss ${HEAVY_LOSS:,.2f}  casual loss ${CASUAL_LOSS:,.2f}  implied parlay share {IMPLIED_PARLAY_SHARE:.2f}  sigma {SIGMA:.3f}")
    for n, df in [("Casual / heavy sims", pd.DataFrame([dict(type="Casual", **summarize(SIM_CASUAL)), dict(type="Heavy", **summarize(SIM_HEAVY))])),
                  ("Groups", groups), ("Sensitivity", sens), ("Poisson", pois), ("Identity", ident), ("Parlay styles", styles),
                  ("Validation 2.7", valid), ("Delegation (w = 0.7)", deleg.query("w == 0.7 and pi in [0.1, 0.2, 0.3]"))]:
        print(f"\n== {n}\n", df.round(3).to_string(index=False))
    for n, df in [("q2_groups", groups), ("q2_bet_size_sensitivity", sens), ("q2_poisson", pois), ("q2_identity_check", ident),
                  ("q2_parlay_styles", styles), ("q2_validation_concentration", valid), ("q2_delegated_betting", deleg)]:
        df.to_csv(n + ".csv", index=False)
    figures()
