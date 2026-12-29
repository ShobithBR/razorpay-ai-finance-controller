import sys
import numpy as np, pandas as pd
rng = np.random.default_rng(42)
n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 5000
df = pd.DataFrame({
    "transaction_id": [f"TXN{10000+i}" for i in range(n)],
    "customer_id": [f"CUST{rng.integers(100, 900)}" for _ in range(n)],
    "amount": np.round(rng.lognormal(7, 1, n), 2),
    "transaction_time": pd.Timestamp("2026-11-01") + pd.to_timedelta(np.sort(rng.integers(0, 60*24*55, n)), unit="m"),
    "payment_method": rng.choice(["UPI", "Card", "NetBanking", "Wallet"], n, p=[.5, .3, .1, .1]),
    "customer_age_days": rng.integers(1, 1500, n),
    "transactions_last_hour": rng.poisson(1.2, n),
    "failed_attempts": rng.poisson(0.3, n),
    "location_change": rng.binomial(1, 0.1, n),
    "new_device": rng.binomial(1, 0.15, n),
})
z = (-5.2 + 0.0001*df.amount + 0.45*df.transactions_last_hour + 0.8*df.failed_attempts
     + 1.2*df.location_change + 1.0*df.new_device - 0.002*df.customer_age_days.clip(upper=60))
p = 1 / (1 + np.exp(-z))
df["is_fraud"] = rng.binomial(1, p)
df.to_csv("transactions.csv", index=False)
print(len(df), "rows, fraud rate", round(df.is_fraud.mean() * 100, 2), "%")