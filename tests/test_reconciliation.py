import asyncio, unittest
from src.bank_integration import (SimulationAdapter, Scenario, MerchantRecord, PaymentStatus,
                                  VerificationState, verify_transaction)

def run(scenario, amount=500000, ref="TXN-1001"):
    sim = SimulationAdapter(); m = MerchantRecord(ref, amount, "INR", PaymentStatus.SUCCESS)
    sim.register(m, scenario)
    return asyncio.run(verify_transaction(sim, m))

class T(unittest.TestCase):
    def test_match(self):
        r = run(Scenario.MATCH); self.assertEqual(r.state, VerificationState.MATCHED); self.assertEqual(r.severity, 0)
    def test_amount_mismatch_5000_vs_500(self):
        r = run(Scenario.AMOUNT_MISMATCH); self.assertEqual(r.state, VerificationState.MISMATCHED)
        self.assertEqual(r.findings[0].code, "AMOUNT_MISMATCH"); self.assertIn("5000.00", r.findings[0].message); self.assertIn("500.00", r.findings[0].message)
        self.assertGreater(r.severity, 0)
    def test_status_mismatch(self):
        r = run(Scenario.STATUS_MISMATCH); self.assertEqual(r.findings[0].code, "STATUS_MISMATCH"); self.assertEqual(r.severity, 85)
    def test_pending_has_no_severity(self):
        r = run(Scenario.PENDING); self.assertEqual(r.state, VerificationState.PENDING); self.assertIsNone(r.severity)
    def test_outage_is_not_fraud_evidence(self):
        r = run(Scenario.UNAVAILABLE); self.assertEqual(r.state, VerificationState.UNAVAILABLE); self.assertIsNone(r.severity); self.assertEqual(r.findings, [])
    def test_not_found(self):
        r = run(Scenario.NOT_FOUND); self.assertEqual(r.findings[0].code, "REFERENCE_NOT_FOUND")
    def test_unreported_refund(self):
        r = run(Scenario.REFUNDED); self.assertEqual(r.findings[0].code, "UNREPORTED_REVERSAL")
    def test_simulation_is_labelled(self):
        self.assertTrue(run(Scenario.MATCH).is_simulation)
    def test_same_reference_same_result(self):
        a, b = SimulationAdapter(), SimulationAdapter(); m = MerchantRecord("TXN-77", 100, "INR", PaymentStatus.SUCCESS)
        self.assertEqual(a.register(m), b.register(m))
    def test_mix_is_mostly_matches(self):
        sim = SimulationAdapter(); n = sum(sim.register(MerchantRecord("T%d" % i, 100, "INR", PaymentStatus.SUCCESS)) == Scenario.MATCH for i in range(2000))
        self.assertTrue(1500 < n < 1850)

if __name__ == "__main__": unittest.main()