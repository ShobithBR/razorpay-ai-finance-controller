"""Demo: the TXN-1001 scenario. The fraud probability below is an ILLUSTRATIVE input; the real
trained model is connected in a later step. Bank and account data are SIMULATED."""
import asyncio
from src.bank_integration import SimulationAdapter, Scenario, MerchantRecord, PaymentStatus, verify_transaction
from src.account_intelligence import AccountSimulationAdapter, AccountScenario, AccountSignals, SignalsUnavailable
from src.risk_engine import assess, explain

async def run(title, bank, acct, p):
    bank_a, acct_a = SimulationAdapter(), AccountSimulationAdapter()
    m = MerchantRecord("TXN-1001", 500000, "INR", PaymentStatus.SUCCESS); bank_a.register(m, bank); acct_a.register("tok_1", acct)
    v = await verify_transaction(bank_a, m)
    try: s = await acct_a.get_risk_signals("tok_1")
    except SignalsUnavailable: s = AccountSignals("tok_1")
    print("=== " + title + " ===\n" + explain(assess("TXN-1001", p, v, s)) + "\n")

async def main():
    await run("Suspicious: Rs 5,000 vs Rs 500, high-risk account, unusual behaviour", Scenario.AMOUNT_MISMATCH, AccountScenario.HIGH, 0.35)
    await run("Clean payment", Scenario.MATCH, AccountScenario.CLEAN, 0.002)
    await run("Bank outage, nothing else suspicious", Scenario.UNAVAILABLE, AccountScenario.CLEAN, 0.002)
asyncio.run(main())