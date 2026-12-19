"""Q2 UK: UKGC FY2024-25 remote betting, GSGB 2025 participation, NatCen Patterns of Play tiers."""
import pandas as pd
from config import Q2_DATA
from q1_uk import UK

UK_ADULTS = 69.3e6 * (1 - 0.182)     # ONS mid-2024 UK pop, minus under-16s (includes 16-17 and NI)
UK_PCT_ONLINE = 0.0841               # GSGB 2025 Table B.9, online sports/racing, past 4 weeks
UK_BETTORS = UK_ADULTS * UK_PCT_ONLINE
UK_TOTAL_LOST, UK_HANDLE = 2630.69e6, 23922.98e6   # UKGC remote betting GGY and turnover
UK_HOLD = UK_TOTAL_LOST / UK_HANDLE
UK_AVG_LOSS = UK_TOTAL_LOST / UK_BETTORS

tiers = pd.DataFrame(dict(tier=["Heavy (top 1%)", "Regular (next 35.4%)", "Casual (bottom 63.6%)"],
                          pct_bettors=[0.01, 0.354, 0.636], pct_losses=[0.364, 0.427, 0.209]))
tiers["avg_loss"] = tiers.pct_losses * UK_TOTAL_LOST / (tiers.pct_bettors * UK_BETTORS)
tiers["pct_of_disposable"] = tiers.avg_loss / UK["disposable"] * 100

b9 = pd.read_csv(Q2_DATA + "gsgb_2025/gsgb2025_table_b_9.csv")
row = b9[b9.iloc[:, 0].str.contains("sports and racing online", na=False)].iloc[0, 1:]
groups = pd.DataFrame(dict(group=[c.replace("(percentage)", "").strip() for c in row.index], rate=row.astype(float).values))
groups["expected_loss_per_person"] = groups.rate * UK_AVG_LOSS

if __name__ == "__main__":
    print(f"UK bettors {UK_BETTORS:,.0f}  hold {UK_HOLD:.4f}  avg loss GBP {UK_AVG_LOSS:,.2f}")
    print(tiers.round(2).to_string(index=False)); print(groups.round(3).to_string(index=False))
    tiers.to_csv("q2_uk_tiers.csv", index=False); groups.to_csv("q2_uk_participation_by_group.csv", index=False)
