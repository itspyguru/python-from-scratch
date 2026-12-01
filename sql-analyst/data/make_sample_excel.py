"""Build samples/fitzone_gym.xlsx: a made-up Pune gym's members and payments, to try "upload your own data"."""
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

random.seed(7)
PLANS = [("Monthly", 1499, 1), ("Quarterly", 3999, 3), ("Half-yearly", 6999, 6), ("Yearly", 11999, 12)]
members, payments = [], []
for mid in range(1, 801):
    joined = date(2025, 1, 1) + timedelta(days=random.randint(0, 640))
    plan, price, months = random.choices(PLANS, weights=[45, 25, 15, 15])[0]
    trainer = random.random() < 0.3
    stay = {"Monthly": 0.88, "Quarterly": 0.85, "Half-yearly": 0.88, "Yearly": 0.9}[plan] + (0.07 if trainer else 0)
    d, active = joined, True
    while d <= date(2026, 11, 30) and active:
        payments.append({"member_id": mid, "paid_on": d, "amount": price + (2000 * months if trainer else 0), "plan": plan,
                         "mode": random.choices(["UPI", "Card", "Cash"], weights=[70, 15, 15])[0]})
        d += timedelta(days=30 * months)
        active = random.random() < stay
    members.append({"member_id": mid, "name": f"Member {mid:03d}", "gender": random.choice(["F", "M"]),
                    "age": random.randint(18, 58), "joined_on": joined, "plan": plan,
                    "personal_trainer": "Yes" if trainer else "No", "status": "Active" if active else "Left"})
out = Path(__file__).parent / "samples" / "fitzone_gym.xlsx"
with pd.ExcelWriter(out) as w:
    pd.DataFrame(members).to_excel(w, sheet_name="Members", index=False)
    pd.DataFrame(payments).to_excel(w, sheet_name="Payments", index=False)
print(out, len(members), "members,", len(payments), "payments")
