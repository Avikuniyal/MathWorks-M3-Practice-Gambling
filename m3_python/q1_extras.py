"""Q1 extras: 1.4 power law, 1.5 Monte Carlo (rent + employer premium), 1.6 validation,
1.8 OECD scale, 1.9 tornado chart."""
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from config import Q1_DATA, SEED, N_SIMS
import q1_model as m

res = m.run_profiles()

# ---- 1.6 validation vs BLS quintile averages ----
q = m.bls.set_index("item")
val = res[["label", "salary", "food", "transport", "health"]].copy()
val["quintile"] = val.salary.map(m.income_quintile)
val["people"] = val.quintile.map(q.loc["People per household"])
val["bls_food"] = val.quintile.map(q.loc["Food"])
val["bls_transport"] = val.quintile.map(q.loc["Transportation"] - q.loc["Vehicle purchases (net outlay)"])
val["bls_health"] = val.quintile.map(q.loc["Healthcare"])
val.to_csv("q1_validation_vs_bls.csv", index=False)

# ---- 1.4 power law E = a * S^b on BLS quintiles ----
inc = q.loc["Income before taxes", ["q1", "q2", "q3", "q4", "q5"]].astype(float)
rows = []
for cat in ["Food", "Housing", "Transportation", "Healthcare"]:
    y = q.loc[cat, ["q1", "q2", "q3", "q4", "q5"]].astype(float)
    b, lna = np.polyfit(np.log(inc), np.log(y), 1)
    r2 = np.corrcoef(np.log(inc), np.log(y))[0, 1] ** 2
    rows.append(dict(category=cat, b=b, a=np.exp(lna), r_squared=r2))
elast = pd.DataFrame(rows); elast.to_csv("q1_income_elasticities.csv", index=False)

# ---- 1.8 OECD-modified equivalence scale ----
scale = {p["label"]: 1 + 0.5 * (p.get("partner_age") is not None) + 0.3 * len(p.get("kid_ages", ())) for p in m.PROFILES}
eq = res[["label", "disposable"]].copy()
eq["oecd_scale"] = eq.label.map(scale)
eq["disposable_per_equiv_adult"] = eq.disposable / eq.oecd_scale
eq.to_csv("q1_equivalized_disposable.csv", index=False)

# ---- 1.5 Monte Carlo: random ZIP rent (HUD SAFMR) + random employer premium (KFF employer types) ----
safmr = pd.read_csv(Q1_DATA + "hud_small_area_fmr_fy2027_by_zip.csv", dtype={"zip_code": str, "hud_area_code": str})
RENT_AREA = {  # label: (HUD area code, bedroom column)
    "Young single, Loudoun VA": ("METRO47900M47900", "safmr_1br"),
    "Single mom, Harris County TX": ("METRO26420M26420", "safmr_2br"),
    "Married, 2 kids, LA County CA": ("METRO31080MM4480", "safmr_2br"),
    "Rural worker, Barbour AL": ("NCNTY01005N01005", "safmr_1br"),
    "Retiree, Loudoun VA": ("METRO47900M47900", "safmr_1br"),
}
prem = m.ehbs.query("figure == 'Figure 6.17' and measure == 'worker_contribution' and plan_type_or_group != 'ALL FIRMS'")
single_draws = prem.loc[prem.coverage == "single", "value"].to_numpy()
family_draws = prem.loc[prem.coverage == "family", "value"].to_numpy()

rng = np.random.default_rng(SEED)
MC = {}   # label -> array of simulated disposable incomes (used by Q3)
mc_rows = []
for _, r in res.iterrows():
    area, col = RENT_AREA[r.label]
    rents = safmr.loc[safmr.hud_area_code == area, col].to_numpy(float)
    rent_draw = 12 * rng.choice(rents, N_SIMS)
    if r.label.startswith("Retiree"):
        health_draw = np.full(N_SIMS, r.health)
    else:
        health_draw = rng.choice(family_draws if r.health > 2000 else single_draws, N_SIMS)
    sim = r.disposable + r.rent - rent_draw + r.health - health_draw
    MC[r.label] = sim
    mc_rows.append(dict(label=r.label, disposable=r.disposable, median_di=np.median(sim),
                        p10_di=np.quantile(sim, .1), p90_di=np.quantile(sim, .9), pct_negative=(sim < 0).mean() * 100))
mc = pd.DataFrame(mc_rows); mc.to_csv("q1_monte_carlo_summary.csv", index=False)
np.savez("q1_monte_carlo_draws.npz", **{k.replace(",", "").replace(" ", "_"): v for k, v in MC.items()})

# ---- 1.9 tornado: LA family, each input +/-20% ----
la_p = next(p for p in m.PROFILES if p["label"].startswith("Married"))
la = res.set_index("label").loc[la_p["label"]]
args = {k: v for k, v in la_p.items() if k not in ("label", "salary")}
run_la = lambda s: m.disposable_income(s, **args)["disposable"]
inputs = {"Salary": la.salary, "Rent": la.rent, "Childcare": la.childcare, "Food": la.food,
          "Transportation": la.transport, "Health (premium + out-of-pocket)": la.health + la.health_oop}
torn = []
for name, v in inputs.items():
    lo, hi = (run_la(v * .8), run_la(v * 1.2)) if name == "Salary" else (la.disposable + .2 * v, la.disposable - .2 * v)
    torn.append(dict(input=name, base_value=v, low=lo, high=hi, swing=abs(hi - lo)))
torn = pd.DataFrame(torn).sort_values("swing"); torn.to_csv("q1_tornado_la_family.csv", index=False)
fig, ax = plt.subplots(figsize=(9, 4.5))
for i, t in enumerate(torn.itertuples()):
    ax.plot([t.low, t.high], [i, i], lw=14, color="#4C9BE8", solid_capstyle="butt")
ax.set_yticks(range(len(torn)), torn.input)
ax.axvline(la.disposable, ls="--", color="black"); ax.axvline(0, color="#D1495B")
ax.xaxis.set_major_formatter(lambda x, _: f"-${-x:,.0f}" if x < 0 else f"${x:,.0f}")
ax.set_title("What moves disposable income most? Married couple, 2 kids, LA County\n"
             "Each input changed by ±20%, others held fixed. Dashed: baseline. Red: $0", fontsize=10)
ax.set_xlabel("Disposable income"); fig.tight_layout(); fig.savefig("q1_tornado_la_family.png", dpi=150); plt.close(fig)

if __name__ == "__main__":
    pd.set_option("display.width", 200)
    for name, df in [("Validation", val), ("Elasticities", elast), ("OECD", eq), ("Monte Carlo", mc), ("Tornado", torn)]:
        print(f"\n== {name}\n", df.round(3).to_string(index=False))
