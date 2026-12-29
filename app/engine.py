import os
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import (precision_score, recall_score, f1_score, average_precision_score,
                             confusion_matrix, precision_recall_curve)

FEATURES = ["amount", "customer_age_days", "transactions_last_hour",
            "failed_attempts", "location_change", "new_device"]
REQUIRED = ["transaction_id", "customer_id", "amount", "transaction_time", "payment_method"] + FEATURES[1:]
COUNTS = ["customer_age_days", "transactions_last_hour", "failed_attempts"]
BINARY = ["location_change", "new_device"]

REASON_TEXT = {
    "amount": "Payment amount",
    "customer_age_days": "Customer account age",
    "transactions_last_hour": "Transactions from this customer in the last hour",
    "failed_attempts": "Failed payment attempts",
    "location_change": "Location change",
    "new_device": "New device",
}

def load(path="transactions.csv"):
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} was not found in {os.getcwd()}. Run 'py gen_data.py' in this folder to create it.")
    df = pd.read_csv(path, parse_dates=["transaction_time"])
    return df.sort_values("transaction_time").reset_index(drop=True)

def split(df, frac=0.7):
    cut = int(len(df) * frac)
    return df.iloc[:cut], df.iloc[cut:]

def models():
    return {
        "Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000)),
        "Random Forest": RandomForestClassifier(n_estimators=200, class_weight="balanced", min_samples_leaf=5, random_state=42),
    }

def _both_classes(y):
    return set(pd.Series(y).unique()) >= {0, 1}

def _safe_ap(y, p):
    return float(average_precision_score(y, p)) if y.sum() > 0 else float("nan")

def select_model(df=None, folds=4):
    """Pick a model with expanding-window cross-validation inside the training period only.
    One-standard-error rule: if Logistic Regression is within one standard error of the best mean PR-AUC, keep it (simpler)."""
    df = load() if df is None else df
    train, _ = split(df)
    if not _both_classes(train["is_fraud"]):
        raise ValueError("The training period needs both fraud and legitimate examples.")
    chunks = np.array_split(np.arange(len(train)), folds + 1)
    scores = {name: [] for name in models()}
    for i in range(folds):
        tr = train.iloc[np.concatenate(chunks[: i + 1])]
        va = train.iloc[chunks[i + 1]]
        if not _both_classes(tr["is_fraud"]) or va["is_fraud"].sum() == 0:
            continue
        for name, m in models().items():
            m.fit(tr[FEATURES], tr["is_fraud"])
            scores[name].append(_safe_ap(va["is_fraud"], m.predict_proba(va[FEATURES])[:, 1]))
    rows = {name: {"mean_pr_auc": float(np.mean(s)), "std": float(np.std(s)), "folds_used": len(s)}
            for name, s in scores.items() if s}
    table = pd.DataFrame(rows).T
    best = "Logistic Regression"
    note = "Not enough fraud cases in the training period for cross-validation; defaulted to Logistic Regression."
    if len(table):
        best = table["mean_pr_auc"].idxmax()
        se = table.loc[best, "std"] / np.sqrt(max(table.loc[best, "folds_used"], 1))
        if best != "Logistic Regression" and "Logistic Regression" in table.index and \
                table.loc["Logistic Regression", "mean_pr_auc"] >= table.loc[best, "mean_pr_auc"] - se:
            best = "Logistic Regression"
            note = "Logistic Regression is within one standard error of the best model, so the simpler model was kept."
        else:
            note = f"{best} had the highest mean validation PR-AUC across folds."
    final = models()[best]
    final.fit(train[FEATURES], train["is_fraud"])
    return {"name": best, "model": final, "medians": train[FEATURES].median(), "validation": table, "note": note,
            "fraud_in_train": int(train["is_fraud"].sum())}

def score_only(m, df):
    out = df.copy()
    out["risk_score"] = (m.predict_proba(out[FEATURES])[:, 1] * 100).round(1)
    return out

def score_df(m, df):
    return score_only(m, df).sort_values("risk_score", ascending=False).reset_index(drop=True)

def explain(m, row, medians):
    """Change in risk score (points) when one input is replaced by its typical (median) value."""
    x = pd.DataFrame([{f: row[f] for f in FEATURES}])
    p0 = m.predict_proba(x)[0, 1] * 100
    items = []
    for f in FEATURES:
        x2 = x.copy(); x2[f] = medians[f]
        items.append((REASON_TEXT[f], f, float(row[f]), float(p0 - m.predict_proba(x2)[0, 1] * 100)))
    return sorted(items, key=lambda t: t[3], reverse=True)

def validate(df):
    issues = []
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return None, [f"Missing required columns: {missing}"]
    n0 = len(df)
    def drop(mask, msg):
        nonlocal df
        c = int(mask.sum())
        if c:
            issues.append(f"Dropped {c} rows: {msg}.")
            df = df[~mask]
    for c in ["transaction_id", "customer_id", "payment_method"]:
        df[c] = df[c].astype(str).str.strip()
        drop(df[c].str.lower().isin(["", "nan", "none", "null"]), f"empty {c}")
    df["transaction_time"] = pd.to_datetime(df["transaction_time"], errors="coerce")
    drop(df["transaction_time"].isna(), "unreadable transaction_time")
    num = ["amount"] + FEATURES[1:]
    for c in num:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    finite = pd.Series(np.isfinite(df[num].to_numpy(dtype=float)).all(axis=1), index=df.index)
    drop(~finite, "missing, non-numeric or infinite numbers")
    drop(df["amount"] <= 0, "amount must be greater than 0")
    drop((df[COUNTS] < 0).any(axis=1), "negative age or count")
    drop(~df[BINARY].isin([0, 1]).all(axis=1), "location_change and new_device must be 0 or 1")
    drop(df.duplicated("transaction_id"), "duplicate transaction_id")
    if "is_fraud" in df.columns:
        df["is_fraud"] = pd.to_numeric(df["is_fraud"], errors="coerce")
        drop(~df["is_fraud"].isin([0, 1]), "is_fraud must be 0 or 1")
        df["is_fraud"] = df["is_fraud"].astype(int)
    else:
        issues.append("No is_fraud column: scoring works, but accuracy metrics are unavailable.")
    if len(df) == 0:
        return None, [f"No valid rows out of {n0:,}."] + issues
    issues.insert(0, f"{len(df):,} of {n0:,} rows are valid.")
    return df.sort_values("transaction_time").reset_index(drop=True), issues

def band_of(rank, n_total, cap_pct):
    k = max(1, int(n_total * cap_pct / 100))
    if rank < k:
        return "High"
    if rank < 3 * k:
        return "Medium"
    return "Low"

def spike_table(d, cutoff, window=7, z=3.0, min_flagged=5):
    """Daily high-risk share vs a rolling baseline over complete calendar days.
    Days with no transactions have no rate (NaN) and are excluded from the baseline, not counted as zero."""
    d = d.assign(day=d["transaction_time"].dt.normalize(), flag=d["risk_score"] >= cutoff)
    t = d.groupby("day").agg(total=("flag", "size"), flagged=("flag", "sum"))
    t = t.reindex(pd.date_range(t.index.min(), t.index.max(), freq="D"), fill_value=0)
    t.index.name = "day"
    t = t.reset_index()
    t["rate"] = np.where(t["total"] > 0, t["flagged"] / t["total"].where(t["total"] > 0, 1), np.nan)
    prev = t["rate"].shift(1)
    t["baseline"] = prev.rolling(window, min_periods=3).mean()
    sd = prev.rolling(window, min_periods=3).std().fillna(0).clip(lower=0.01)
    t["z"] = (t["rate"] - t["baseline"]) / sd
    t["alert"] = (t["z"] >= z) & (t["flagged"] >= min_flagged) & (t["total"] > 0)
    return t

def make_burst(day, k=80, seed=7):
    r = np.random.default_rng(seed)
    base = pd.Timestamp(day).normalize()
    return pd.DataFrame({
        "transaction_id": [f"SIM-BURST-{i}" for i in range(k)],
        "customer_id": [f"CUSTSIM{r.integers(1, 6)}" for _ in range(k)],
        "amount": np.round(r.lognormal(8, 0.4, k), 2),
        "transaction_time": base + pd.to_timedelta(r.integers(60, 60 * 20, k), unit="m"),
        "payment_method": "Card",
        "customer_age_days": r.integers(1, 10, k),
        "transactions_last_hour": r.integers(5, 9, k),
        "failed_attempts": r.integers(2, 5, k),
        "location_change": 1, "new_device": 1,
    })

def stream_batch(n, t0, seed, start_id):
    """Synthetic payment events for the live-stream demo. No labels, not real payments."""
    r = np.random.default_rng(seed)
    risky = r.random(n) < 0.08
    df = pd.DataFrame({
        "transaction_id": [f"LIVE{start_id + i}-{seed}" for i in range(n)],
        "customer_id": [f"CUST{r.integers(100, 900)}" for _ in range(n)],
        "amount": np.round(r.lognormal(7, 1, n), 2),
        "transaction_time": pd.Timestamp(t0) + pd.to_timedelta(np.sort(r.integers(1, 60, n)), unit="s"),
        "payment_method": r.choice(["UPI", "Card", "NetBanking", "Wallet"], n, p=[.5, .3, .1, .1]),
        "customer_age_days": r.integers(1, 1500, n),
        "transactions_last_hour": r.poisson(1.2, n),
        "failed_attempts": r.poisson(0.3, n),
        "location_change": r.binomial(1, 0.1, n),
        "new_device": r.binomial(1, 0.15, n),
    })
    df.loc[risky, "transactions_last_hour"] = r.integers(4, 9, risky.sum())
    df.loc[risky, "failed_attempts"] = r.integers(2, 5, risky.sum())
    df.loc[risky, "new_device"] = 1
    df.loc[risky, "location_change"] = 1
    df.loc[risky, "customer_age_days"] = r.integers(1, 15, risky.sum())
    return df

def evaluate(threshold=0.5):
    df = load()
    train, test = split(df)
    if not _both_classes(train["is_fraud"]):
        raise ValueError("The training period needs both fraud and legitimate examples.")
    rows = {}
    for name, m in models().items():
        m.fit(train[FEATURES], train["is_fraud"])
        p = m.predict_proba(test[FEATURES])[:, 1]
        pred = (p >= threshold).astype(int)
        tn, fp, fn, tp = confusion_matrix(test["is_fraud"], pred, labels=[0, 1]).ravel()
        rows[name] = dict(precision=precision_score(test["is_fraud"], pred, zero_division=0),
                          recall=recall_score(test["is_fraud"], pred, zero_division=0),
                          f1=f1_score(test["is_fraud"], pred, zero_division=0),
                          pr_auc=_safe_ap(test["is_fraud"], p),
                          tp=int(tp), fp=int(fp), fn=int(fn), tn=int(tn))
    return pd.DataFrame(rows).T, len(train), len(test), int(test["is_fraud"].sum())

def pr_curves():
    df = load()
    train, test = split(df)
    out = []
    if test["is_fraud"].sum() == 0:
        return pd.DataFrame(columns=["recall", "precision", "model"]), 0.0
    for name, m in models().items():
        m.fit(train[FEATURES], train["is_fraud"])
        p = m.predict_proba(test[FEATURES])[:, 1]
        pr, rc, _ = precision_recall_curve(test["is_fraud"], p)
        out.append(pd.DataFrame({"recall": rc, "precision": pr, "model": name}))
    return pd.concat(out), float(test["is_fraud"].mean())

if __name__ == "__main__":
    r, ntr, nte, nfr = evaluate()
    print(f"train={ntr} test={nte} test_fraud={nfr}")
    print(r.round(3))