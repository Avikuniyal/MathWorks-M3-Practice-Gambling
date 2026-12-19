# q2_params.py  (owner: Avik)
# Turns the decisions in docs/Q2_DECISIONS.md into the two CSVs the engine reads.
# Reads:  data/out/q1_personas.csv (falls back to data/stubs/), data/raw/q2_lookup.csv
# Writes: data/out/q2_participation.csv, data/out/q2_params.csv
import csv
import os

# ---- fixed numbers from Q2_DECISIONS.md -------------------------------------
SEGMENTS = ["heavy", "weekly", "monthly", "occasional"]
BETS_PER_YEAR = {"heavy": 510, "weekly": 119, "monthly": 29, "occasional": 3}
STAKE_MULT = {"heavy": 1.5, "weekly": 1.0, "monthly": 1.0, "occasional": 1.0}
NATIONAL_SHARE = {"heavy": 0.23, "weekly": 0.39, "monthly": 0.20, "occasional": 0.18}

AVG_LOSS_PER_BETTOR = 16.96e9 / 23.6e6      # Decision 8, about $719
MEAN_BETTOR_INCOME = 92900                  # lognormal median 74,852, sigma 0.658
PARLAY_SHARE_NATIONAL = 0.314               # Decision 6
STRAIGHT_EDGE = 0.0516                      # Decision 7
PARLAY_EDGE = 1 - 0.9545 ** 5               # Decision 7, 5 legs at -110
KID_PARLAY_SHARE = 0.357                    # Decision 9


def age_band(age):
    age = int(float(age))
    if age < 35:
        return "18-34"
    if age < 50:
        return "35-49"
    if age < 65:
        return "50-64"
    return "65+"


def sex_code(sex):
    s = str(sex).strip().upper()
    if s.startswith("M"):
        return "M"
    if s.startswith("F") or s.startswith("W"):
        return "F"
    raise ValueError("unknown sex value: " + str(sex))


def load_lookup(path):
    table = {}
    with open(path) as f:
        for row in csv.DictReader(f):
            table[(row["age_band"], row["sex"])] = row
    return table


def personas_path():
    if os.path.exists("data/out/q1_personas.csv"):
        return "data/out/q1_personas.csv"
    print("WARNING: data/out/q1_personas.csv missing, using the stub")
    return "data/stubs/q1_personas.csv"


def main():
    lookup = load_lookup("data/raw/q2_lookup.csv")

    # 1. participation, segment mix and parlay share per persona
    out_rows = []
    with open(personas_path()) as f:
        for p in csv.DictReader(f):
            key = (age_band(p["age"]), sex_code(p["sex"]))
            L = lookup[key]
            out_rows.append([p["label"], L["p_bettor"], L["share_heavy"], L["share_weekly"],
                             L["share_monthly"], L["share_occasional"], L["parlay_share"]])
    with open("data/out/q2_participation.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["label", "p_bettor", "share_heavy", "share_weekly",
                    "share_monthly", "share_occasional", "parlay_share"])
        w.writerows(out_rows)
    print("wrote q2_participation.csv,", len(out_rows), "personas")

    # 2. calibration: one base fraction b so the average bettor loses $719
    #    expected loss = b x income x sum(share x mult x bets) x edge
    weighted_bets = 0
    for s in SEGMENTS:
        weighted_bets = weighted_bets + NATIONAL_SHARE[s] * STAKE_MULT[s] * BETS_PER_YEAR[s]
    edge = PARLAY_SHARE_NATIONAL * PARLAY_EDGE + (1 - PARLAY_SHARE_NATIONAL) * STRAIGHT_EDGE
    base_frac = AVG_LOSS_PER_BETTOR / (MEAN_BETTOR_INCOME * weighted_bets * edge)

    mean_bets = 0
    for s in SEGMENTS:
        mean_bets = mean_bets + NATIONAL_SHARE[s] * BETS_PER_YEAR[s]
    avg_bet = base_frac * MEAN_BETTOR_INCOME * weighted_bets / mean_bets

    with open("data/out/q2_params.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["segment", "bets_per_year", "stake_mult", "base_frac"])
        for s in SEGMENTS:
            w.writerow([s, BETS_PER_YEAR[s], STAKE_MULT[s], base_frac])
    print("wrote q2_params.csv")

    # 3. checks to paste into the paper
    print("avg loss per bettor:", round(AVG_LOSS_PER_BETTOR, 2), "(target 719)")
    print("sum share x mult x bets:", round(weighted_bets, 2), "(expect 228.7)")
    print("model hold:", round(edge, 4), "(actual 2025: 0.1016)")
    print("base_frac:", base_frac, "(expect about 3.36e-4)")
    print("mean bets per bettor:", round(mean_bets, 1), "(NJ 2019 ~149, NY 2025 ~159)")
    print("average bet:", round(avg_bet, 2), "(NY 2025: $42)")
    print("kid edge check at w=1, parlay", KID_PARLAY_SHARE, ":",
          round(KID_PARLAY_SHARE * PARLAY_EDGE + (1 - KID_PARLAY_SHARE) * STRAIGHT_EDGE, 4))


if __name__ == "__main__":
    main()
