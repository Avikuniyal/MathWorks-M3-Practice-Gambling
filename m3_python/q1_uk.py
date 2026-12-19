"""Q1 UK: Manchester single, 28, GBP 35,000, no car. 2026/27 England rules."""
import pandas as pd

def uk_income_tax(salary):
    taxable = max(salary - 12570, 0)
    basic = min(taxable, 37700) * 0.20
    higher = max(min(taxable, 125140 - 12570) - 37700, 0) * 0.40
    additional = max(salary - 125140, 0) * 0.45
    return basic + higher + additional

def uk_ni(salary):
    return 0.08 * max(min(salary, 50270) - 12570, 0) + 0.02 * max(salary - 50270, 0)

def uk_disposable(salary=35000):
    r = dict(label="UK single, Manchester", salary=salary,
             income_tax=uk_income_tax(salary), ni=uk_ni(salary),
             rent=1015 * 12,                 # ONS 1-bed Manchester, Nov 2026
             council_tax=1541.36 * 0.75,     # Band A 2026/27, 25% single-person discount
             food=33.63 * 52,                # DEFRA Family Food FYE2025, per person per week, at home
             energy=2166,                    # Ofgem cap Jan-Mar 2027, typical household
             transport=800,                  # Bee Network annual bus pass
             health=0)                       # NHS
    r["disposable"] = salary - sum(v for k, v in r.items() if k not in ("label", "salary"))
    return r

UK = uk_disposable()
if __name__ == "__main__":
    print(pd.DataFrame([UK]).round(2).to_string(index=False))
    pd.DataFrame([UK]).to_csv("q1_uk_result.csv", index=False)
