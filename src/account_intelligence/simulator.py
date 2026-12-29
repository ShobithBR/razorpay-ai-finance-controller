"""Synthetic account signals for local testing. Not a real bank or provider feed."""
import hashlib
from enum import Enum
from typing import Dict, Optional
from .base import (AccountRiskAdapter, AccountSignals, RiskCategory, AuthOutcome, Tri, SignalsUnavailable)

class AccountScenario(str, Enum):
    CLEAN = "clean"; MEDIUM = "medium"; HIGH = "high"; AUTH_FAILED = "auth_failed"
    CONFIRMED_FRAUD = "confirmed_fraud"; REPEATED_ATTEMPTS = "repeated_attempts"; UNKNOWN = "unknown"

_MIX = [(AccountScenario.CLEAN, 0.80), (AccountScenario.MEDIUM, 0.08), (AccountScenario.HIGH, 0.04),
        (AccountScenario.AUTH_FAILED, 0.03), (AccountScenario.REPEATED_ATTEMPTS, 0.02),
        (AccountScenario.CONFIRMED_FRAUD, 0.01), (AccountScenario.UNKNOWN, 0.02)]

def _pick(token):
    u = int(hashlib.sha256(token.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    acc = 0.0
    for sc, w in _MIX:
        acc += w
        if u <= acc: return sc
    return AccountScenario.CLEAN

class AccountSimulationAdapter(AccountRiskAdapter):
    name = "account-simulation"; is_simulation = True
    def __init__(self): self._sc: Dict[str, AccountScenario] = {}
    def register(self, token: str, scenario: Optional[AccountScenario] = None):
        self._sc[token] = scenario or _pick(token); return self._sc[token]
    async def get_risk_signals(self, token):
        sc = self._sc.get(token) or self.register(token)
        if sc == AccountScenario.UNKNOWN: raise SignalsUnavailable("simulated: no signal from provider")
        kw = dict(account_token=token, source="SIMULATION", is_simulation=True)
        if sc == AccountScenario.CLEAN: return AccountSignals(category=RiskCategory.LOW, auth_outcome=AuthOutcome.SUCCESS, confirmed_fraud=Tri.NO, suspicious_attempts_24h=0, **kw)
        if sc == AccountScenario.MEDIUM: return AccountSignals(category=RiskCategory.MEDIUM, auth_outcome=AuthOutcome.SUCCESS, suspicious_attempts_24h=1, **kw)
        if sc == AccountScenario.HIGH: return AccountSignals(category=RiskCategory.HIGH, auth_outcome=AuthOutcome.SUCCESS, suspicious_attempts_24h=2, **kw)
        if sc == AccountScenario.AUTH_FAILED: return AccountSignals(category=RiskCategory.LOW, auth_outcome=AuthOutcome.FAILED, **kw)
        if sc == AccountScenario.REPEATED_ATTEMPTS: return AccountSignals(category=RiskCategory.MEDIUM, suspicious_attempts_24h=7, **kw)
        return AccountSignals(category=RiskCategory.HIGH, confirmed_fraud=Tri.YES, **kw)