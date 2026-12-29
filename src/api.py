from dataclasses import asdict
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import pandas as pd
from src.bank_integration import SimulationAdapter, Scenario, MerchantRecord, PaymentStatus, verify_transaction
from src.account_intelligence import AccountSimulationAdapter, AccountScenario
from src.risk_engine import assess, explain
from src.risk_engine.model import FraudModel

app = FastAPI(title="MerchantShield AI (prototype)")
model = FraudModel()
NOTICE = "Bank verification and account signals are SIMULATED scenarios, not live provider connections."

class Payment(BaseModel):
    transaction_id: str
    amt: float
    trans_date_trans_time: str
    dob: str
    lat: float
    long: float
    merch_lat: float
    merch_long: float
    city_pop: int
    category: str
    bank_scenario: str = "MATCH"
    account_scenario: str = "CLEAN"

@app.get("/health")
def health():
    return {"status": "ok", "model_threshold": model.threshold, "notice": NOTICE,
            "bank_scenarios": [s.name for s in Scenario], "account_scenarios": [s.name for s in AccountScenario],
            "categories": model.cats}

@app.post("/assess")
async def assess_payment(p: Payment):
    try: bank = Scenario[p.bank_scenario.upper()]
    except KeyError: raise HTTPException(422, "bank_scenario must be one of %s" % [s.name for s in Scenario])
    try: acct = AccountScenario[p.account_scenario.upper()]
    except KeyError: raise HTTPException(422, "account_scenario must be one of %s" % [s.name for s in AccountScenario])
    if p.category not in model.cats: raise HTTPException(422, "category must be one of %s" % model.cats)
    df = pd.DataFrame([p.model_dump()])
    prob = float(model.predict_proba(df)[0])
    b, a = SimulationAdapter(), AccountSimulationAdapter()
    rec = MerchantRecord(p.transaction_id, int(round(p.amt * 100)), "USD", PaymentStatus.SUCCESS)
    b.register(rec, bank); a.register("tok", acct)
    v = await verify_transaction(b, rec); s = await a.get_risk_signals("tok")
    r = assess(p.transaction_id, prob, v, s, thr=model.threshold, block=0.97)
    return {"assessment": asdict(r), "explanation": explain(r), "notice": NOTICE}