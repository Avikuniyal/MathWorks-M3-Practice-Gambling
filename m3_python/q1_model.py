"""Q1: disposable income model (Python port of the R model).
disposable = salary - taxes - rent - food - health premium - health out-of-pocket - childcare - transportation
Run from the project folder; DATA points at the Q1 CSV folder."""
import math
import numpy as np
import pandas as pd

DATA = "lets_go_gambling_csv/"   # Q1 data folder
BLS_FILE = "bls_ce_2024_essentials_by_income_quintile.csv"

fed_brackets = pd.read_csv(DATA + "irs_federal_income_tax_brackets_2026.csv")
fed_std = pd.read_csv(DATA + "irs_federal_standard_deduction_2025_2026.csv")
st_brackets = pd.read_csv(DATA + "us_state_income_tax_brackets_2015_2026.csv")
st_ded = pd.read_csv(DATA + "us_state_income_tax_deductions_exemptions_2015_2026.csv")
fmr = pd.read_csv(DATA + "hud_fmr_fy2027_by_county.csv", dtype={"fips": str, "county_fips5": str, "state": str})
food_plan = pd.read_csv(DATA + "usda_food_plan_costs_2007_2026.csv")
ehbs = pd.read_csv(DATA + "kff_ehbs_2025_premiums_and_worker_contributions.csv")
ndcp = pd.read_csv(DATA + "ndcp_childcare_prices_long_2022.csv", dtype={"county_fips5": str})
bls = pd.read_csv(BLS_FILE)

# ---------- taxes ----------
def federal_tax(salary, status="single", n_kids=0):
    std = fed_std.query("tax_year == 2026 and filing_status == @status").standard_deduction.iloc[0]
    taxable = max(salary - std, 0)
    b = fed_brackets[(fed_brackets.filing_status == status) & (taxable > fed_brackets.taxable_income_over)]
    tax = 0.0 if b.empty else (lambda r: r.tax_on_income_below_bracket + r.rate * (taxable - r.taxable_income_over))(
        b.loc[b.bracket_order.idxmax()])
    ctc = 2200 * n_kids                       # Child Tax Credit
    used = min(ctc, tax)
    refund = min(ctc - used, 1700 * n_kids)   # refundable part
    return tax - used - refund

def fica_tax(salary, status="single"):
    extra_thresh = 250000 if status == "married_filing_jointly" else 200000
    return 0.062 * min(salary, 184500) + 0.0145 * salary + 0.009 * max(salary - extra_thresh, 0)

def state_tax(salary, st, status="single"):
    fs = "married_joint" if status == "married_filing_jointly" else "single"
    br = st_brackets.query("tax_year == 2026 and state_abbr == @st and filing_status == @fs").sort_values("bracket_order")
    if br.empty or not br.has_wage_income_tax.iloc[0]:
        return 0.0
    d = st_ded.query("tax_year == 2026 and state_abbr == @st").iloc[0]
    couple = fs == "married_joint"
    ded = d.std_deduction_couple if couple else d.std_deduction_single
    ded = 0 if pd.isna(ded) else ded
    ex = d.exemption_couple if couple else d.exemption_single
    ex = 0 if pd.isna(ex) else ex
    ex_is_credit = str(d.exemption_couple_note if couple else d.exemption_single_note) == "credit"
    taxable = max(salary - ded - (0 if ex_is_credit else ex), 0)
    mins = br.bracket_min.tolist()
    nxt = mins[1:] + [math.inf]
    tax = sum(r * max(min(taxable, hi) - lo, 0) for r, lo, hi in zip(br.rate, mins, nxt))
    if ex_is_credit:
        tax = max(tax - ex, 0)
    return tax

# ---------- essentials ----------
def annual_rent(county, kids=0):
    bedrooms = min(1 + math.ceil(kids / 2), 4)
    return 12 * fmr.loc[fmr.county_fips5 == county, f"fmr_{bedrooms}"].iloc[0]

_food = food_plan.query("geographic_area == 'Mainland U.S.' and food_plan == 'Low-Cost' and date == '2026-11-01' "
                        "and frequency == 'Monthly' and fam_indv == 'Individual'")

def _age_band(age, sex):
    if age < 2:  return ("Child", "1 year")
    if age < 4:  return ("Child", "2-3 years")
    if age < 6:  return ("Child", "4-5 years")
    if age < 9:  return ("Child", "6-8 years")
    if age < 12: return ("Child", "9-11 years")
    band = "12-13 years" if age < 14 else "14-18 years" if age < 19 else "19-50 years" if age < 51 else "51-70 years" if age < 71 else "71+ years"
    return (sex, band)

def monthly_food(age, sex):
    g, a = _age_band(age, sex)
    return _food.loc[(_food.group == g) & (_food.age == a), "cost"].iloc[0]

def annual_food(age, sex, partner_age=None, partner_sex=None, kid_ages=()):
    total = monthly_food(age, sex)
    if partner_age is not None:
        total += monthly_food(partner_age, partner_sex)
    for k in kid_ages:
        total += monthly_food(k, None)
    return 12 * total

_contrib = ehbs.query("figure == 'Figure 6.17' and row_label == 'ALL FIRMS' and measure == 'worker_contribution'")

def annual_health(age, has_partner=False, n_kids=0):
    if age >= 65:
        return 185 * 12
    cov = "family" if (has_partner or n_kids > 0) else "single"
    return _contrib.loc[_contrib.coverage == cov, "value"].iloc[0]

_ndcp = ndcp.query("provider_type == 'center' and statistic == 'median'")

def annual_childcare(county, kid_ages=()):
    total = 0.0
    for k in kid_ages:
        if k >= 13:
            continue
        grp = "infant" if k < 2 else "toddler" if k < 3 else "preschool" if k < 5 else "school_age"
        price = _ndcp.loc[(_ndcp.county_fips5 == county) & (_ndcp.age_group == grp), "annual_price"]
        if price.empty or pd.isna(price.iloc[0]):
            st = fmr.loc[fmr.county_fips5 == county, "stusps"].iloc[0]
            p = _ndcp.loc[(_ndcp.state_abbreviation == st) & (_ndcp.age_group == grp), "annual_price"].median()
        else:
            p = price.iloc[0]
        total += p * 1.109          # 2022 -> current price inflation factor
    return total

_bq = bls.set_index("item")
BLS_Q = pd.DataFrame({
    "oop_per_person": (_bq.loc["Healthcare"] - _bq.loc["Health insurance"]) / _bq.loc["People per household"],
    "transport_hh": _bq.loc["Transportation"] - _bq.loc["Vehicle purchases (net outlay)"],
}).drop(index="all")

def income_quintile(salary):
    return "q1" if salary < 29932 else "q2" if salary < 57452 else "q3" if salary < 94511 else "q4" if salary < 155925 else "q5"

TRANSPORT_SINGLE = 9741 * (6953 / 13318)   # BLS one-person ratio applied to essential transport

def disposable_income(salary, age, sex, st, county, status="single",
                      partner_age=None, partner_sex=None, kid_ages=()):
    kid_ages = list(kid_ages)
    has_partner = partner_age is not None
    hh_size = 1 + has_partner + len(kid_ages)
    q = BLS_Q.loc[income_quintile(salary)]
    fica = 0 if age >= 65 else fica_tax(salary, status)
    taxes = federal_tax(salary, status, sum(k < 17 for k in kid_ages)) + fica + state_tax(salary, st, status)
    out = dict(salary=salary, taxes=taxes,
               rent=annual_rent(county, len(kid_ages)),
               food=annual_food(age, sex, partner_age, partner_sex, kid_ages),
               health=annual_health(age, has_partner, len(kid_ages)),
               health_oop=q.oop_per_person * hh_size,
               childcare=annual_childcare(county, kid_ages),
               transport=q.transport_hh if hh_size > 1 else TRANSPORT_SINGLE)
    out["disposable"] = salary - sum(v for k, v in out.items() if k != "salary")
    out["hh_size"] = hh_size
    return out

# ---------- personas (salaries from BLS weekly earnings x 52 and Census medians) ----------
census = pd.read_csv(DATA + "census_hinc02_2025_income_summary_by_age.csv").query("race_group == 'All Races'")
def census_median(group): return census.loc[census.age_group == group, "median_income"].iloc[0]

PROFILES = [
    dict(label="Young single, Loudoun VA", salary=805 * 52, age=24, sex="Male", st="VA", county="51107"),
    dict(label="Single mom, Harris County TX", salary=1143 * 52, age=34, sex="Female", st="TX", county="48201",
         status="head_of_household", kid_ages=(4, 8)),
    dict(label="Married, 2 kids, LA County CA", salary=census_median("35 to 44"), age=40, sex="Male", st="CA",
         county="06037", status="married_filing_jointly", partner_age=38, partner_sex="Female", kid_ages=(6, 11)),
    dict(label="Rural worker, Barbour AL", salary=1395 * 52, age=45, sex="Male", st="AL", county="01005"),
    dict(label="Retiree, Loudoun VA", salary=census_median("65 to 74"), age=70, sex="Female", st="VA", county="51107"),
]

def run_profiles(profiles=PROFILES):
    rows = []
    for p in profiles:
        args = {k: v for k, v in p.items() if k != "label"}
        rows.append({"label": p["label"], **disposable_income(**args)})
    return pd.DataFrame(rows)

if __name__ == "__main__":
    res = run_profiles()
    pd.set_option("display.width", 200)
    print(res.round(2).to_string(index=False))
    res.to_csv("q1_disposable_income_results.csv", index=False)
