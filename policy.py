import numpy as np
import engine
from engine import FEATURES

REVIEW_COST = 50

def run():
    df = engine.load()
    train, test = engine.split(df)
    cut = int(len(train) * 0.8)
    tr, val = train.iloc[:cut], train.iloc[cut:]
    m = engine.models()["Logistic Regression"]
    m.fit(tr[FEATURES], tr["is_fraud"])
    pv = m.predict_proba(val[FEATURES])[:, 1]
    best_t, best_net = 0.5, -1e18
    for t in np.arange(0.05, 0.96, 0.05):
        flag = pv >= t
        net = val.loc[flag & (val.is_fraud == 1), "amount"].sum() - REVIEW_COST * flag.sum()
        if net > best_net:
            best_t, best_net = round(float(t), 2), net
    m.fit(train[FEATURES], train["is_fraud"])
    pt = m.predict_proba(test[FEATURES])[:, 1]
    flag = pt >= best_t
    fr = test["is_fraud"] == 1
    print("threshold chosen on validation:", best_t)
    print("flagged:", int(flag.sum()), "| fraud caught:", int((flag & fr).sum()), "of", int(fr.sum()))
    print("fraud value caught: Rs", round(test.loc[flag & fr, "amount"].sum()))
    print("fraud value missed: Rs", round(test.loc[~flag & fr, "amount"].sum()))
    print("review cost: Rs", REVIEW_COST * int(flag.sum()))

if __name__ == "__main__":
    run()