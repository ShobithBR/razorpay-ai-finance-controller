import joblib, numpy as np, pandas as pd

class FraudModel:
    def __init__(self, path="models/fraud_model.joblib"):
        b = joblib.load(path)
        self.model, self.features, self.cats, self.threshold = b["model"], b["features"], b["categories"], b["threshold"]

    def predict_proba(self, df: pd.DataFrame):
        t = pd.to_datetime(df["trans_date_trans_time"]); dob = pd.to_datetime(df["dob"])
        la1, lo1, la2, lo2 = [np.radians(df[c]) for c in ("lat", "long", "merch_lat", "merch_long")]
        h = np.sin((la2-la1)/2)**2 + np.cos(la1)*np.cos(la2)*np.sin((lo2-lo1)/2)**2
        X = pd.DataFrame({"amt": df["amt"], "log_amt": np.log1p(df["amt"]), "hour": t.dt.hour, "dow": t.dt.dayofweek,
            "age": (t - dob).dt.days / 365.25, "dist_km": 6371 * 2 * np.arcsin(np.sqrt(h)), "city_pop": df["city_pop"],
            "category": pd.Categorical(df["category"], categories=self.cats).codes})
        return self.model.predict_proba(X[self.features])[:, 1]