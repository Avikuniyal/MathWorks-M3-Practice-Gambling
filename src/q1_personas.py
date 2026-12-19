# Owner: Karthik | items 1.1, 1.6 | writes data/out/q1_personas.csv
"""Item 1.1: tax on a 2026 salary (federal income + FICA + state income).

    tax(salary, state, filing)        -> total tax in dollars
    tax_parts(salary, state, filing)  -> (federal, fica, state_tax)

filing is "single" or "mfj"; state is a two-letter code like "VA".
Run `python src/q1_personas.py` to check it. Needs pandas and openpyxl.

Assumes W-2 wages only and the standard deduction. Leaves out tax credits (CTC,
EITC, state credits), dependents' exemptions, pre-tax 401(k)/health premiums and
local income taxes. State phase-outs are applied for Ohio only.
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

SS_RATE = _param("social_security_rate_employee")
SS_WAGE_BASE = _param("social_security_wage_base_2026")
MEDICARE_RATE = _param("medicare_rate_employee")

# Not in model_inputs.csv. Fixed in law: https://www.irs.gov/taxtopics/tc560
ADDL_MEDICARE_RATE = 0.009
ADDL_MEDICARE_THRESHOLD = {"single": 200000, "mfj": 250000}


def federal_tax(salary, filing):
    f = FEDERAL[filing]
    return bracket_tax(max(0, salary - f["std_deduction"]), f["brackets"])


def fica(salary, filing):
    social_security = SS_RATE * min(salary, SS_WAGE_BASE)
    medicare = MEDICARE_RATE * salary
    addl_medicare = ADDL_MEDICARE_RATE * max(0, salary - ADDL_MEDICARE_THRESHOLD[filing])
    return social_security + medicare + addl_medicare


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


def state_tax(salary, state, filing):
    s = STATES[state]
    if s["no_income_tax"] or state in WAGES_NOT_TAXED:
        return 0
    f = s[filing]
    exempt = ohio_exemption(salary, filing) if state == "OH" else f["exempt"]
    return bracket_tax(max(0, salary - f["std"] - exempt), f["brackets"])


# ---------- Interface for the rest of the model (don't rename) ----------

def tax_parts(salary, state, filing):
    return (federal_tax(salary, filing), fica(salary, filing), state_tax(salary, state, filing))


def tax(salary, state, filing):
    return sum(tax_parts(salary, state, filing))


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


if __name__ == "__main__":
    check_tax()
