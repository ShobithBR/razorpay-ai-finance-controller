import asyncio, unittest
from src.bank_integration import SimulationAdapter, Scenario, MerchantRecord, PaymentStatus, verify_transaction
from src.account_intelligence import (AccountSimulationAdapter, AccountScenario, AccountSignals, SignalsUnavailable, Tri)
from src.risk_engine import combine, model_risk, account_risk, priority_band, assess, explain

async def signals(acct):
    a = AccountSimulationAdapter(); a.register("t", acct)
    try: return await a.get_risk_signals("t")
    except SignalsUnavailable: return AccountSignals("t")

def full(bank, acct, p):
    sim = SimulationAdapter(); m = MerchantRecord("TXN-1001", 500000, "INR", PaymentStatus.SUCCESS); sim.register(m, bank)
    v = asyncio.run(verify_transaction(sim, m)); s = asyncio.run(signals(acct))
    return assess("TXN-1001", p, v, s)

class T(unittest.TestCase):
    def test_corrected_example_is_76_5(self):
        self.assertEqual(combine(85, 70, 65)[0], 76.5)
    def test_missing_component_is_weighted_average_of_known(self):
        s, c = combine(85, None, 65); self.assertEqual(c, 0.7); self.assertTrue(65 <= s <= 85)
    def test_missing_never_exceeds_strongest_evidence(self):
        s, _ = combine(40, None, 20); self.assertLessEqual(s, 40)
    def test_nothing_known(self):
        self.assertEqual(combine(None, None, None), (None, 0.0))
    def test_model_scale(self):
        self.assertEqual(model_risk(0.0), 0); self.assertAlmostEqual(model_risk(0.02), 50)
        self.assertAlmostEqual(model_risk(0.5), 90); self.assertAlmostEqual(model_risk(1), 100)
        self.assertLess(model_risk(0.01), model_risk(0.1))
    def test_bands(self):
        self.assertEqual([priority_band(x) for x in (10, 30, 59.9, 60, 76.5, 85)], ["LOW", "MEDIUM", "MEDIUM", "HIGH", "HIGH", "CRITICAL"])
    def test_unknown_account_is_not_clean_or_risky(self):
        r = full(Scenario.MATCH, AccountScenario.UNKNOWN, 0.001)
        self.assertIsNone(r.components["A"]); self.assertIn("ACCOUNT_SIGNAL_UNKNOWN", [c for c, _ in r.reason_codes])
    def test_bank_outage_does_not_raise_score(self):
        ok = full(Scenario.MATCH, AccountScenario.CLEAN, 0.01); out = full(Scenario.UNAVAILABLE, AccountScenario.CLEAN, 0.01)
        self.assertLessEqual(out.score, max(ok.components["M"], ok.components["A"]) + 0.01)
        self.assertIsNone(out.components["V"]); self.assertLess(out.confidence, 1)
    def test_confirmed_fraud_floor(self):
        self.assertGreaterEqual(account_risk(AccountSignals("t", confirmed_fraud=Tri.YES)), 95)
    def test_demo_scenario_is_high_priority_and_explained(self):
        r = full(Scenario.AMOUNT_MISMATCH, AccountScenario.HIGH, 0.35)
        self.assertIn(r.priority, ("HIGH", "CRITICAL")); codes = [c for c, _ in r.reason_codes]
        self.assertIn("AMOUNT_MISMATCH", codes); self.assertIn("ACCOUNT_RISK_HIGH", codes); self.assertIn("MODEL_ELEVATED_FRAUD_SCORE", codes)
        self.assertIn("human approval", r.recommended_action); self.assertTrue(r.uses_simulated_inputs)
    def test_clean_case_is_low(self):
        self.assertEqual(full(Scenario.MATCH, AccountScenario.CLEAN, 0.002).priority, "LOW")
    def test_mismatch_alone_is_not_a_fraud_claim(self):
        r = full(Scenario.AMOUNT_MISMATCH, AccountScenario.CLEAN, 0.002)
        self.assertNotIn("fraud confirmed", explain(r).lower()); self.assertLess(r.score, 85)

if __name__ == "__main__": unittest.main()