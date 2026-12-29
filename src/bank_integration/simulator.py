"""Simulation adapter: synthetic provider responses for local testing.
It is NOT a bank connection. Every record it returns is marked is_simulation=True."""
import hashlib
from enum import Enum
from typing import Dict, Optional
from .base import (PaymentProviderAdapter, ProviderPayment, ProviderUnavailable, MerchantRecord,
                   PaymentStatus, SettlementStatus, RefundStatus)

class Scenario(str, Enum):
    MATCH = "match"; AMOUNT_MISMATCH = "amount_mismatch"; STATUS_MISMATCH = "status_mismatch"
    PENDING = "pending"; UNAVAILABLE = "unavailable"; NOT_FOUND = "not_found"; REFUNDED = "refunded"

_MIX = [(Scenario.MATCH, 0.84), (Scenario.AMOUNT_MISMATCH, 0.04), (Scenario.STATUS_MISMATCH, 0.03),
        (Scenario.PENDING, 0.04), (Scenario.UNAVAILABLE, 0.02), (Scenario.NOT_FOUND, 0.02), (Scenario.REFUNDED, 0.01)]

def _pick(reference_id: str) -> Scenario:
    u = int(hashlib.sha256(reference_id.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    acc = 0.0
    for sc, w in _MIX:
        acc += w
        if u <= acc: return sc
    return Scenario.MATCH

class SimulationAdapter(PaymentProviderAdapter):
    name = "simulation"; is_simulation = True

    def __init__(self):
        self._truth: Dict[str, MerchantRecord] = {}
        self._scenario: Dict[str, Scenario] = {}

    def register(self, rec: MerchantRecord, scenario: Optional[Scenario] = None) -> Scenario:
        sc = scenario or _pick(rec.reference_id)
        self._truth[rec.reference_id] = rec; self._scenario[rec.reference_id] = sc
        return sc

    def _sc(self, ref):
        if ref not in self._scenario: return Scenario.NOT_FOUND
        return self._scenario[ref]

    async def verify_payment(self, reference_id):
        sc = self._sc(reference_id)
        if sc == Scenario.UNAVAILABLE: raise ProviderUnavailable("simulated provider outage")
        if sc == Scenario.NOT_FOUND: return None
        t = self._truth[reference_id]
        amount, status = t.amount, t.status
        if sc == Scenario.AMOUNT_MISMATCH: amount = t.amount // 10
        if sc == Scenario.STATUS_MISMATCH: status = PaymentStatus.FAILED
        if sc == Scenario.PENDING: status = PaymentStatus.PENDING
        return ProviderPayment(reference_id, amount, t.currency, status, "SIMULATION", True)

    async def get_payment_status(self, reference_id):
        p = await self.verify_payment(reference_id)
        if p is None: raise ProviderUnavailable("reference not found")
        return p.status

    async def get_settlement_status(self, reference_id):
        sc = self._sc(reference_id)
        if sc == Scenario.UNAVAILABLE: raise ProviderUnavailable("simulated provider outage")
        if sc in (Scenario.NOT_FOUND, Scenario.PENDING, Scenario.STATUS_MISMATCH): return SettlementStatus.NOT_APPLICABLE
        return SettlementStatus.SETTLED

    async def get_refund_status(self, reference_id):
        sc = self._sc(reference_id)
        if sc == Scenario.UNAVAILABLE: raise ProviderUnavailable("simulated provider outage")
        return RefundStatus.FULL if sc == Scenario.REFUNDED else RefundStatus.NONE