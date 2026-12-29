import asyncio, pandas as pd
from src.bank_integration import SimulationAdapter, Scenario, MerchantRecord, PaymentStatus, verify_transaction
from src.account_intelligence import AccountSimulationAdapter, AccountScenario
from src.risk_engine import assess, explain
from src.risk_engine.model import FraudModel

m = FraudModel()
d = pd.read_csv("data/fraudTest.csv", index_col=0, nrows=200000)
d["p"] = m.predict_proba(d)
fr = d[d.is_fraud == 1]
cases = [
    ("Real fraud the model MISSED; SIMULATED bank mismatch + high-risk account", fr[fr.p < 0.1].head(1), Scenario.AMOUNT_MISMATCH, AccountScenario.HIGH),
    ("Real fraud the model CAUGHT; SIMULATED bank and account clean", fr[fr.p >= m.threshold].head(1), Scenario.MATCH, AccountScenario.CLEAN),
    ("Real normal payment; SIMULATED bank and account clean", d[d.is_fraud == 0].head(1), Scenario.MATCH, AccountScenario.CLEAN),
]

async def run(title, row, bank, acct):
    r = row.iloc[0]; tid = r["trans_num"][:8]
    b, a = SimulationAdapter(), AccountSimulationAdapter()
    rec = MerchantRecord(tid, int(round(r["amt"] * 100)), "USD", PaymentStatus.SUCCESS)
    b.register(rec, bank); a.register("tok", acct)
    v = await verify_transaction(b, rec); s = await a.get_risk_signals("tok")
    print("=== %s ===\n(dataset label: is_fraud=%d, model probability=%.3f)" % (title, r["is_fraud"], r["p"]))
    print(explain(assess(tid, float(r["p"]), v, s, thr=m.threshold, block=0.97)) + "\n")

async def main():
    for c in cases: await run(*c)
asyncio.run(main())