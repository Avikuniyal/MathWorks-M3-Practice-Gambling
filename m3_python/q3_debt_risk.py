"""Q3: chance of ending the year in debt = random rent + employer premium (Q1 Monte Carlo) + random betting year (Q2)."""
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from config import SEED
from q1_extras import MC
from q2_us import SIM_CASUAL, SIM_HEAVY

rng = np.random.default_rng(SEED + 1)
rows = []
for label, di in MC.items():
    nb = (di < 0).mean() * 100
    ca = (di + rng.permutation(SIM_CASUAL) < 0).mean() * 100
    he = (di + rng.permutation(SIM_HEAVY) < 0).mean() * 100
    rows.append(dict(label=label, no_bet=nb, casual=ca, heavy=he, casual_added=ca - nb, heavy_added=he - nb))
risk = pd.DataFrame(rows)

def figure():
    d = risk.sort_values("heavy")
    y = np.arange(len(d)); h = 0.27
    fig, ax = plt.subplots(figsize=(9, 5))
    for off, col, name, c in [(-h, "no_bet", "No betting", "#B3B3B3"), (0, "casual", "Casual bettor", "#4C9BE8"), (h, "heavy", "Heavy bettor", "#D1495B")]:
        bars = ax.barh(y + off, d[col], height=h, color=c, label=name)
        ax.bar_label(bars, labels=[f"{v:.1f}%" for v in d[col]], padding=3, fontsize=8)
    ax.set_yticks(y, d.label); ax.set_xlim(0, 110)
    ax.set_xlabel("Simulated years ending in debt (%)")
    ax.set_title("Chance of ending the year in debt, by household and betting level\n"
                 "10,000 simulated years each: random ZIP-level rent, employer premium and betting results", fontsize=10)
    hs, ls = ax.get_legend_handles_labels(); ax.legend(hs[::-1], ls[::-1], loc="lower right", frameon=False)
    fig.tight_layout(); fig.savefig("q3_debt_risk_figure.png", dpi=150); plt.close(fig)

if __name__ == "__main__":
    print(risk.round(2).to_string(index=False))
    risk.to_csv("q3_debt_risk_combined.csv", index=False); figure()
