import json, numpy as np, pandas as pd, joblib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score, precision_recall_curve

def feats(df, cats):
    t = pd.to_datetime(df["trans_date_trans_time"]); dob = pd.to_datetime(df["dob"])
    la1, lo1, la2, lo2 = [np.radians(df[c]) for c in ("lat", "long", "merch_lat", "merch_long")]
    h = np.sin((la2-la1)/2)**2 + np.cos(la1)*np.cos(la2)*np.sin((lo2-lo1)/2)**2
    return pd.DataFrame({"amt": df["amt"], "log_amt": np.log1p(df["amt"]), "hour": t.dt.hour, "dow": t.dt.dayofweek,
        "age": (t - dob).dt.days / 365.25, "dist_km": 6371 * 2 * np.arcsin(np.sqrt(h)), "city_pop": df["city_pop"],
        "category": pd.Categorical(df["category"], categories=cats).codes})

tr = pd.read_csv("data/fraudTrain.csv", index_col=0).sort_values("trans_date_trans_time")
te = pd.read_csv("data/fraudTest.csv", index_col=0)
cats = sorted(tr["category"].unique()); cut = int(len(tr) * 0.8)
fit, val = tr.iloc[:cut], tr.iloc[cut:]
Xf, Xv, Xt = feats(fit, cats), feats(val, cats), feats(te, cats)
m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.1, categorical_features=[Xf.columns.get_loc("category")], random_state=42)
m.fit(Xf, fit["is_fraud"])

pv = m.predict_proba(Xv)[:, 1]; p, r, th = precision_recall_curve(val["is_fraud"], pv)
f1 = 2*p[:-1]*r[:-1] / (p[:-1] + r[:-1] + 1e-12); thr = float(th[f1.argmax()])
pt = m.predict_proba(Xt)[:, 1]; y = te["is_fraud"].values; flag = pt >= thr
tp = int((flag & (y == 1)).sum())
top = np.argsort(-pt)[:int(len(pt) * 0.01)]
res = {"test_rows": len(te), "test_fraud": int(y.sum()), "roc_auc": roc_auc_score(y, pt), "pr_auc": average_precision_score(y, pt),
       "threshold_chosen_on_validation": thr, "precision": tp / max(int(flag.sum()), 1), "recall": tp / int(y.sum()),
       "flagged": int(flag.sum()), "recall_in_top_1pct_of_scores": float(y[top].sum() / y.sum())}
print(json.dumps(res, indent=2))
joblib.dump({"model": m, "features": list(Xf.columns), "categories": cats, "threshold": thr}, "models/fraud_model.joblib")
json.dump(res, open("models/metrics.json", "w"), indent=2)