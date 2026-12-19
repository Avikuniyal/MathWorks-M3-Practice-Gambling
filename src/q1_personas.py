# Owner: Karthik | items 1.1, 1.6 | writes data/out/q1_personas.csv
"""Items 1.1 and 1.6: tax, essentials and disposable income for each persona.

disposable = income - taxes - rent - food - health premium - out-of-pocket health
             - childcare - transportation (vehicle purchases left out)

    tax(salary, state, filing)        -> total tax in dollars
    tax_parts(salary, state, filing)  -> (federal, fica, state_tax)

filing is "single", "mfj" or "hoh"; state is a two-letter code like "VA".
Run `python src/q1_personas.py` to check everything and write
data/out/q1_personas.csv. Needs pandas and openpyxl.

tax() assumes W-2 wages only and the standard deduction. Personas also get the
Child Tax Credit, and the retiree gets retirement-income rules instead of FICA.
Leaves out EITC, state credits except California's exemption credit, state
exemptions for dependents, pre-tax 401(k)/health premiums and local income
taxes. State phase-outs are applied for Ohio only.
"""
import math
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
INPUTS_FILE = RAW_DIR / "model_inputs.csv"
STATE_FILE = RAW_DIR / "2026-State-Individual-Income-Tax-Rates-Brackets.xlsx"

INF = float("inf")
FILINGS = ["single", "mfj"]


def bracket_tax(income, brackets):
    """Tax on income, where brackets is [(upper, rate), ...] ending at INF."""
    total = 0
    lower = 0
    for upper, rate in brackets:
        if income > lower:
            total += rate * (min(income, upper) - lower)
        lower = upper
    return total


# ---------- Federal income tax and FICA ----------

_inputs = pd.read_csv(INPUTS_FILE).set_index("parameter")["value"]


def _param(name):
    return float(_inputs[name])


def federal_brackets(filing):
    brackets = [(_param(f"fed_bracket_{filing}_{pct}pct_top"), pct / 100)
                for pct in [10, 12, 22, 24, 32, 35]]
    return brackets + [(INF, 0.37)]     # the 37% bracket has no top, so it isn't in the CSV


FEDERAL = {
    filing: {
        "std_deduction": _param(f"fed_std_deduction_{filing}_2026"),
        "brackets": federal_brackets(filing),
    }
    for filing in FILINGS
}

# Head of household. The brackets are not in model_inputs.csv:
# IRS Rev. Proc. 2025-32, Table 2 (tax year 2026).
FEDERAL["hoh"] = {
    "std_deduction": _param("fed_std_deduction_hoh_2026"),
    "brackets": [(17700, 0.10), (67450, 0.12), (105700, 0.22), (201750, 0.24),
                 (256200, 0.32), (640600, 0.35), (INF, 0.37)],
}

SS_RATE = _param("social_security_rate_employee")
SS_WAGE_BASE = _param("social_security_wage_base_2026")
MEDICARE_RATE = _param("medicare_rate_employee")

# Not in model_inputs.csv. Fixed in law: https://www.irs.gov/taxtopics/tc560
ADDL_MEDICARE_RATE = 0.009
ADDL_MEDICARE_THRESHOLD = {"single": 200000, "mfj": 250000, "hoh": 200000}

# Child Tax Credit per child under 17: Rev. Proc. 2025-32 sec. 4.05
CTC_PER_CHILD = 2200
CTC_REFUNDABLE_MAX = 1700


def federal_tax(salary, filing):
    f = FEDERAL[filing]
    return bracket_tax(max(0, salary - f["std_deduction"]), f["brackets"])


def fica(salary, filing):
    social_security = SS_RATE * min(salary, SS_WAGE_BASE)
    medicare = MEDICARE_RATE * salary
    addl_medicare = ADDL_MEDICARE_RATE * max(0, salary - ADDL_MEDICARE_THRESHOLD[filing])
    return social_security + medicare + addl_medicare


def child_tax_credit(federal, kids_under_17):
    """Credit received: cancels federal tax first, then refunds up to $1,700 per child.

    The phase-outs ($200k, $400k joint) and the earned-income limit on the refund
    don't bind for any persona, so they are not modeled.
    """
    credit = CTC_PER_CHILD * kids_under_17
    used = min(credit, federal)
    return used + min(credit - used, CTC_REFUNDABLE_MAX * kids_under_17)


# ---------- State income tax ----------

STATE_ABBREV = {
    "Ala.": "AL", "Alaska": "AK", "Ariz.": "AZ", "Ark.": "AR", "Calif.": "CA", "Colo.": "CO",
    "Conn.": "CT", "Del.": "DE", "Fla.": "FL", "Ga.": "GA", "Hawaii": "HI", "Idaho": "ID",
    "Ill.": "IL", "Ind.": "IN", "Iowa": "IA", "Kans.": "KS", "Ky.": "KY", "La.": "LA",
    "Maine": "ME", "Md.": "MD", "Mass.": "MA", "Mich.": "MI", "Minn.": "MN", "Miss.": "MS",
    "Mo.": "MO", "Mont.": "MT", "Nebr.": "NE", "Nev.": "NV", "N.H.": "NH", "N.J.": "NJ",
    "N.M.": "NM", "N.Y.": "NY", "N.C.": "NC", "N.D.": "ND", "Ohio": "OH", "Okla.": "OK",
    "Ore.": "OR", "Pa.": "PA", "R.I.": "RI", "S.C.": "SC", "S.D.": "SD", "Tenn.": "TN",
    "Tex.": "TX", "Utah": "UT", "Vt.": "VT", "Va.": "VA", "Wash.": "WA", "W.Va.": "WV",
    "Wis.": "WI", "Wyo.": "WY", "D.C.": "DC",
}


def to_number(x):
    """'3,000' -> 3000.0; 'none', 'n.a.', '$966 credit' and blanks -> None."""
    if isinstance(x, (int, float)):
        return None if math.isnan(x) else float(x)
    try:
        return float(str(x).replace("$", "").replace(",", "").strip())
    except ValueError:
        return None


def state_code(cell):
    """'Ariz. (e, f, u, vv)' -> 'AZ'. Footnote rows and blanks -> None."""
    if not isinstance(cell, str):
        return None
    return STATE_ABBREV.get(cell.split("(")[0].strip())


def to_brackets(rows):
    """[(lower, rate), ...] from the sheet -> [(upper, rate), ...] for bracket_tax."""
    rows = sorted(rows)
    if rows and rows[0][0] > 0:
        rows = [(0, 0.0)] + rows        # income below the first threshold is untaxed
    uppers = [lower for lower, _ in rows[1:]] + [INF]
    return [(upper, rate) for upper, (_, rate) in zip(uppers, rows)]


def load_states(path):
    """Read every state's brackets, standard deduction and personal exemption.

    Sheet columns: 0 state | 1, 3 single rate, lower threshold | 4, 6 mfj rate,
    lower threshold | 7, 8 std deduction single, mfj | 9, 10 exemption single, mfj.
    A state spans one row per bracket, with its name only on the first.
    """
    sheet = pd.read_excel(path, sheet_name="2026", header=None)
    states = {}
    current = None
    for _, row in sheet.iloc[2:].iterrows():            # rows 0-1 are headers
        first = row[0]
        if isinstance(first, str) and len(first) > 40:  # reached the footnotes
            break
        code = state_code(first)
        if code:
            current = code
            states[current] = {
                "no_income_tax": str(row[1]).strip().lower() == "none",
                "single": {"rows": [], "std": to_number(row[7]) or 0, "exempt": to_number(row[9]) or 0},
                "mfj": {"rows": [], "std": to_number(row[8]) or 0, "exempt": to_number(row[10]) or 0},
            }
        if current is None:
            continue
        for filing, rate_col, threshold_col in [("single", 1, 3), ("mfj", 4, 6)]:
            rate, threshold = to_number(row[rate_col]), to_number(row[threshold_col])
            if rate is not None and threshold is not None:
                states[current][filing]["rows"].append((threshold, rate))
    for s in states.values():
        for filing in FILINGS:
            s[filing]["brackets"] = to_brackets(s[filing].pop("rows"))
    return states


STATES = load_states(STATE_FILE)

# Washington's listed rates apply to capital gains only (sheet footnote tt).
WAGES_NOT_TAXED = {"WA"}


def ohio_exemption(salary, filing):
    """Ohio's exemption shrinks with income (sheet footnote dd); salary stands in for AGI."""
    if salary <= 40000:
        per_person = 2400
    elif salary <= 80000:
        per_person = 2150
    elif salary <= 500000:
        per_person = 1900
    else:
        per_person = 0
    return per_person * (2 if filing == "mfj" else 1)


# California's personal exemption is a credit, not a deduction (sheet footnote h).
EXEMPTION_CREDIT = {"CA": {"single": 153, "mfj": 306}}


def state_tax(salary, state, filing):
    if filing == "hoh":         # the sheet has no head-of-household columns; the only
        filing = "single"       # hoh persona lives in Texas, which has no income tax
    s = STATES[state]
    if s["no_income_tax"] or state in WAGES_NOT_TAXED:
        return 0
    f = s[filing]
    exempt = ohio_exemption(salary, filing) if state == "OH" else f["exempt"]
    credit = EXEMPTION_CREDIT.get(state, {}).get(filing, 0)
    return max(0, bracket_tax(max(0, salary - f["std"] - exempt), f["brackets"]) - credit)


# ---------- Interface for the rest of the model (don't rename) ----------

def tax_parts(salary, state, filing):
    return (federal_tax(salary, filing), fica(salary, filing), state_tax(salary, state, filing))


def tax(salary, state, filing):
    return sum(tax_parts(salary, state, filing))


# ---------- Retiree tax (single, 65+, Virginia) ----------

# $68,800 is more than a typical Social Security check, so we split the income:
# the average retired-worker benefit, and the rest as pension/IRA withdrawals.
# Neither part is wages, so there is no FICA.
SS_BENEFIT = 2071 * 12          # SSA 2026 COLA fact sheet, average retired worker
EXTRA_STD_65 = 2050             # 2026 extra standard deduction, single, 65+ (IRS)
SENIOR_DEDUCTION = 6000         # 2025-2028; shrinks above $75,000 (6% rate: recheck; no effect here)
VA_AGE_DEDUCTION = 12000        # Va. Code 58.1-322.03; shrinks $1 per $1 over $50,000
VA_AGE_EXEMPTION = 800          # extra exemption at 65+, same section, 2b


def taxable_social_security(benefit, other_income):
    """Federally taxable part of Social Security for a single filer (26 USC 86).

    TODO source check: the $25,000 and $34,000 thresholds were not looked up.
    """
    combined = other_income + benefit / 2
    if combined <= 25000:
        return 0
    if combined <= 34000:
        return min(benefit / 2, (combined - 25000) / 2)
    middle = min(benefit / 2, 4500)
    return min(0.85 * benefit, middle + 0.85 * (combined - 34000))


def retiree_tax_va(income):
    """Federal + Virginia tax for a single Virginian aged 65+ with no wages."""
    benefit = min(SS_BENEFIT, income)
    other = income - benefit
    agi = other + taxable_social_security(benefit, other)
    senior = max(0, SENIOR_DEDUCTION - 0.06 * max(0, agi - 75000))
    federal = federal_tax(max(0, agi - EXTRA_STD_65 - senior), "single")
    # Virginia does not tax Social Security, so only the other income counts. It can
    # be combined with the age deduction (tax.virginia.gov/subtractions).
    age_deduction = max(0, VA_AGE_DEDUCTION - max(0, other - 50000))
    state = state_tax(max(0, other - age_deduction - VA_AGE_EXEMPTION), "VA", "single")
    return federal + state


# ---------- Out-of-pocket health and transportation (BLS) ----------

# 2025 BLS Consumer Expenditure averages by income fifth, poorest to richest.
QUINTILE_FILE = RAW_DIR / "bls_ce_quintiles_2025.csv"
_bls = pd.read_csv(QUINTILE_FILE).set_index("item")
QUINTILES = ["Lowest 20 percent", "Second 20 percent", "Third 20 percent",
             "Fourth 20 percent", "Highest 20 percent"]

# The 2025 file has no line for health insurance or vehicle purchases. We take the
# 2025 totals and keep the 2024 split. 2024 dollars, BLS CE 2024 quintile table:
HEALTHCARE_2024 = [3445, 4826, 5676, 7247, 9771]
INSURANCE_2024 = [2153, 3194, 3842, 4913, 6160]
TRANSPORT_2024 = [5105, 8430, 11657, 15952, 25378]
VEHICLES_2024 = [1718, 2925, 4121, 5945, 11938]

# Lowest income in fifths 2-5. The 2025 file has no cutoffs, so the 2024 ones are
# scaled by growth in average income, $104,207 (2024) to the 2025 value.
# This matters for the single mom: $59,436 is in the second fifth with scaled cutoffs
# (disposable -$4,352) but the third with the 2024 cutoffs (-$6,961).
_growth = _bls.loc["Income before taxes", "All consumer units"] / 104207
QUINTILE_CUTOFFS = [c * _growth for c in [29932, 57452, 94511, 155925]]

# One-person households: all-household 2025 transportation without vehicle purchases,
# times one-person / all-household transportation in 2024 ($6,953 / $13,318).
# TODO source check: $6,953 is from our R model; confirm it in the BLS CE 2024 "size of
# consumer unit" table (FRED series CXUTRANSLB0502M).
# This replaces the earlier $9,741 base, whose source we could not trace.
TRANSPORT_ONE_PERSON = (_bls.loc["Transportation", "All consumer units"]
                        * (1 - 5337 / 13318) * (6953 / 13318))


def quintile(income):
    """0 for the poorest fifth of households, 4 for the richest."""
    return sum(income >= cutoff for cutoff in QUINTILE_CUTOFFS)


def health_out_of_pocket(income, people):
    """Health spending other than premiums: BLS per-person average x household size."""
    q = quintile(income)
    share = 1 - INSURANCE_2024[q] / HEALTHCARE_2024[q]
    col = _bls[QUINTILES[q]]
    return col["Healthcare"] * share / col["People"] * people


def transport(income, people):
    """Yearly transportation without vehicle purchases (many households buy no car)."""
    if people == 1:
        return TRANSPORT_ONE_PERSON
    q = quintile(income)
    return _bls.loc["Transportation", QUINTILES[q]] * (1 - VEHICLES_2024[q] / TRANSPORT_2024[q])


# ---------- Personas ----------

# These sources are too big for the repo, so the values used are written out here.
# rent       HUD FY2027 Fair Market Rent for the county, per month, with utilities;
#            1 bedroom, or 2 with two kids
# food       USDA Low-Cost plan, Nov 2026, per month, one number per person
# premium    KFF Employer Health Benefits Survey 2025, Figure 6.17, worker's share
# childcare  Labor Dept. childcare price database 2022, county median for centers,
#            per year, kids under 13 only
PREMIUM_SINGLE = 1440
PREMIUM_FAMILY = 6850
PREMIUM_MEDICARE = 185 * 12     # 2025 Part B, the same year as the KFF premiums
CHILDCARE_INFLATION = 324.122 / 292.655     # CPI-U: Nov 2025 (BLS) / 2022 average
# TODO source check: the 2022 average, 292.655, was not looked up.

# Income: BLS weekly earnings x 52, or Census 2025 median household income by age of
# householder (HINC-02). The last persona is the parent for the kid-betting question
# (2.8): male and 50-64 to match Decision 9, with a teenager. He is in Illinois
# because online betting is legal there and it has no local income tax.
PERSONAS = [
    dict(label="Young single Loudoun VA", age=24, sex="Male", salary=805 * 52,
         state="VA", filing="single", adults=1, kid_ages=[],
         rent=2204, food=[319.3], premium=PREMIUM_SINGLE, childcare=[]),
    dict(label="Single mom Harris TX", age=34, sex="Female", salary=1143 * 52,
         state="TX", filing="hoh", adults=1, kid_ages=[4, 8],
         rent=1497, food=[277.9, 180.6, 263.2], premium=PREMIUM_FAMILY,
         childcare=[8684, 8112]),
    dict(label="Married 2 kids LA CA", age=40, sex="Male", salary=114100,
         state="CA", filing="mfj", adults=2, kid_ages=[6, 11],
         rent=2964, food=[319.3, 277.9, 263.2, 273.3], premium=PREMIUM_FAMILY,
         childcare=[10326, 10326]),
    dict(label="Rural worker Barbour AL", age=45, sex="Male", salary=1395 * 52,
         state="AL", filing="single", adults=1, kid_ages=[],
         rent=846, food=[319.3], premium=PREMIUM_SINGLE, childcare=[]),
    dict(label="Retiree Loudoun VA", age=70, sex="Female", salary=68800,
         state="VA", filing="single", adults=1, kid_ages=[], retired=True,
         rent=2204, food=[270.4], premium=PREMIUM_MEDICARE, childcare=[]),
    dict(label="Parent of teen Cook IL", age=52, sex="Male", salary=120200,
         state="IL", filing="mfj", adults=2, kid_ages=[15, 13],   # wife 50, son 15, daughter 13
         rent=2011, food=[301.2, 277.9, 323.2, 270.9], premium=PREMIUM_FAMILY,
         childcare=[]),
]

OUT_FILE = Path(__file__).resolve().parents[1] / "data" / "out" / "q1_personas.csv"
COLUMNS = ["label", "age", "sex", "salary", "state", "adults", "kids", "disposable"]


def budget(p):
    """Yearly taxes and essentials for one persona, and what is left."""
    salary = p["salary"]
    people = p["adults"] + len(p["kid_ages"])
    if p.get("retired"):
        taxes = retiree_tax_va(salary)
    else:
        under_17 = sum(age < 17 for age in p["kid_ages"])
        taxes = (tax(salary, p["state"], p["filing"])
                 - child_tax_credit(federal_tax(salary, p["filing"]), under_17))
    costs = {
        "taxes": taxes,
        "rent": 12 * p["rent"],
        "food": 12 * sum(p["food"]),
        "premium": p["premium"],
        "health_oop": health_out_of_pocket(salary, people),
        "childcare": sum(p["childcare"]) * CHILDCARE_INFLATION,
        "transport": transport(salary, people),
    }
    return {**costs, "disposable": salary - sum(costs.values())}


def personas_table():
    rows = [{**p, "kids": len(p["kid_ages"]), "disposable": round(budget(p)["disposable"], 2)}
            for p in PERSONAS]
    return pd.DataFrame(rows)[COLUMNS]


# ---------- Checks ----------

def check_tax():
    """Compare against hand-worked cases; raises AssertionError on a mismatch."""
    assert len(STATES) == 51, f"expected 50 states + DC, loaded {len(STATES)}"
    cases = [
        # salary, state, filing, federal, fica, state tax (None = not worked by hand)
        (15000, "TX", "single", 0, 1147.50, 0),
        (20000, "TX", "single", 390, 1530, 0),
        (60000, "TX", "single", 5020, 4590, 0),
        (250000, "TX", "single", 51304, 15514, 0),
        (95000, "TX", "mfj", 7040, 7267.50, 0),
        (55000, "VA", "single", None, None, 2348.40),
        (95000, "OH", "mfj", None, None, 1791.625),
        (30000, "OH", "single", None, None, 42.625),
        (40000, "FL", "mfj", None, None, 0),
    ]
    for salary, state, filing, *expected in cases:
        got = tax_parts(salary, state, filing)
        for name, g, e in zip(["federal", "fica", "state"], got, expected):
            assert e is None or abs(g - e) < 0.01, \
                f"{salary} {state} {filing}: {name} = {g:,.3f}, expected {e:,.3f}"
        print(f"PASS {salary:>7,} {state} {filing:<6} total tax = {sum(got):,.2f}")


def check_personas():
    """Hand-worked values for the persona budget."""
    def close(got, expected):
        assert abs(got - expected) < 0.01, f"got {got:,.3f}, expected {expected:,.3f}"

    # hoh $59,436: taxable 35,286 -> 1,770 + 12% x 17,586 = 3,880.32
    close(federal_tax(59436, "hoh"), 3880.32)
    # Two kids: 4,400 credit cancels that tax, and the other 519.68 is refunded
    close(child_tax_credit(3880.32, 2), 4400)
    close(child_tax_credit(0, 2), 3400)             # refund capped at 1,700 each
    # CA $114,100 joint: taxable 103,020 -> 3,250.98, less the 306 credit
    close(state_tax(114100, "CA", "mfj"), 2944.98)

    close(taxable_social_security(20000, 10000), 0)         # combined 20,000
    close(taxable_social_security(20000, 20000), 2500)      # half of 30,000 - 25,000
    close(taxable_social_security(24852, 43948), 21124.20)  # 85% cap
    # Federal: 65,072.20 - 24,150 = 40,922.20 -> 1,240 + 12% x 28,522.20 = 4,662.664
    # Virginia: 43,948 - 12,000 - 800 - 9,680 = 21,468 -> 720 + 5.75% x 4,468 = 976.91
    close(retiree_tax_va(68800), 5639.574)

    assert [quintile(x) for x in [20000, 41860, 70000, 114100, 200000]] == [0, 1, 2, 3, 4]
    # Third fifth, one person: 6,099 x (1 - 3,842/5,676) / 2.5 = 788.27
    close(health_out_of_pocket(72540, 1), 788.27)
    # 13,492 x 7,981/13,318 x 6,953/13,318 = 4,221.12
    close(transport(72540, 1), 4221.12)
    # Fourth fifth, family: 16,203 x 10,007/15,952 = 10,164.45
    close(transport(114100, 4), 10164.45)
    # Alabama worker: 72,540 - 16,040.11 tax - 10,152 rent - 3,831.60 food
    #                 - 1,440 premium - 788.27 - 4,221.12 = 36,066.90
    rural = next(p for p in PERSONAS if p["state"] == "AL")
    close(budget(rural)["disposable"], 36066.90)

    table = personas_table()
    assert list(table.columns) == COLUMNS
    assert list(table["kids"]) == [0, 2, 2, 0, 0, 2]
    for p in PERSONAS:          # one food cost per person
        assert len(p["food"]) == p["adults"] + len(p["kid_ages"]), p["label"]
    print("PASS persona budget checks")


if __name__ == "__main__":
    check_tax()
    check_personas()
    print(pd.DataFrame([{"label": p["label"], **budget(p)} for p in PERSONAS])
          .round(0).to_string(index=False))
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    personas_table().to_csv(OUT_FILE, index=False)
    print(f"wrote {OUT_FILE}")
