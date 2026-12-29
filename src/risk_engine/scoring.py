"""Unified risk engine. Three independent components, each 0-100:
M = model risk, V = verification inconsistency severity, A = account risk.  R = 0.50 M + 0.30 V + 0.20 A.
The weights are engineering starting values, not validated probabilities; tune them on labelled data.
A component that is not known (pending/unavailable/unknown) is left out and the weights of the known
components are rescaled, so the result is a weighted average of real evidence only. A missing response can
never push the score above the strongest evidence that exists. Confidence = share of weight that was known."""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from src.bank_integration import VerificationResult, VerificationState
from src.account_intelligence import AccountSignals, RiskCategory, AuthOutcome, Tri

WEIGHTS = {"M": 0.50, "V": 0.30, "A": 0.20}

def model_risk(p: float, thr: float = 0.02, block: float = 0.5) -> float:
    """Map fraud probability to a 0-100 review-priority scale: 0->0, review threshold->50, block level->90, 1->100.
    This is a calibration for ranking, not a probability."""
    p = min(max(p, 0.0), 1.0)
    if p <= thr: return 50 * p / thr
    if p <= block: return 50 + 40 * (p - thr) / (block - thr)
    return 90 + 10 * (p - block) / (1 - block)

def verification_risk(v: VerificationResult) -> Optional[float]:
    return None if v.severity is None else float(v.severity)

def account_risk(s: AccountSignals) -> Optional[float]:
    base = {RiskCategory.LOW: 10, RiskCategory.MEDIUM: 50, RiskCategory.HIGH: 80}.get(s.category)
    known = base is not None or s.auth_outcome != AuthOutcome.UNKNOWN or s.confirmed_fraud != Tri.UNKNOWN or s.suspicious_attempts_24h is not None
    if not known: return None
    a = base if base is not None else 10
    if s.auth_outcome == AuthOutcome.FAILED: a = max(a, 60)
    if s.suspicious_attempts_24h is not None:
        if s.suspicious_attempts_24h >= 6: a = max(a, 85)
        elif s.suspicious_attempts_24h >= 3: a = max(a, 70)
    if s.confirmed_fraud == Tri.YES: a = max(a, 95)
    return float(a)

def combine(M: Optional[float], V: Optional[float], A: Optional[float], weights: Dict[str, float] = WEIGHTS) -> Tuple[Optional[float], float]:
    vals = {"M": M, "V": V, "A": A}
    known = {k: v for k, v in vals.items() if v is not None}
    if not known: return None, 0.0
    w = sum(weights[k] for k in known)
    return round(sum(weights[k] * v for k, v in known.items()) / w, 1), round(w / sum(weights.values()), 2)

def priority_band(score: Optional[float]) -> str:
    if score is None: return "UNSCORED"
    return "LOW" if score < 30 else "MEDIUM" if score < 60 else "HIGH" if score < 85 else "CRITICAL"

@dataclass
class RiskAssessment:
    transaction_id: str
    score: Optional[float]; confidence: float; priority: str
    fraud_probability: float
    components: Dict[str, Optional[float]]
    verification_state: str; account_category: str
    reason_codes: List[Tuple[str, str]] = field(default_factory=list)
    recommended_action: str = ""
    uses_simulated_inputs: bool = False

ACTIONS = {"CRITICAL": "Urgent manual investigation. Preserve evidence and verify the source records.",
           "HIGH": "Manual investigation. Preserve evidence and verify the source records.",
           "MEDIUM": "Queue for routine analyst review.", "LOW": "No action. Continue monitoring.",
           "UNSCORED": "Not enough evidence to score. Collect more data."}

def assess(txn_id: str, fraud_probability: float, verification: VerificationResult, account: AccountSignals,
           thr: float = 0.02, block: float = 0.5) -> RiskAssessment:
    M = model_risk(fraud_probability, thr, block); V = verification_risk(verification); A = account_risk(account)
    score, conf = combine(M, V, A)
    if score is not None: score = round(max(score, 0.8 * max(x for x in (M, V, A) if x is not None)), 1)
    band = priority_band(score)
    rc: List[Tuple[str, str]] = []
    if M >= 50: rc.append(("MODEL_ELEVATED_FRAUD_SCORE", "Model fraud probability %.3f is above the review threshold %.3f" % (fraud_probability, thr)))
    for f in verification.findings: rc.append((f.code, f.message))
    if verification.state == VerificationState.PENDING: rc.append(("VERIFICATION_PENDING", "Provider confirmation is pending. This is not a risk finding."))
    if verification.state == VerificationState.UNAVAILABLE: rc.append(("VERIFICATION_UNAVAILABLE", "Provider did not respond. This is not a risk finding."))
    if account.category in (RiskCategory.MEDIUM, RiskCategory.HIGH): rc.append(("ACCOUNT_RISK_" + account.category.value.upper(), "Provider reports %s account risk" % account.category.value))
    if account.auth_outcome == AuthOutcome.FAILED: rc.append(("AUTH_FAILED", "Payment authentication failed"))
    if account.confirmed_fraud == Tri.YES: rc.append(("CONFIRMED_FRAUD_INDICATOR", "Provider reports a confirmed fraud indicator"))
    if (account.suspicious_attempts_24h or 0) >= 3: rc.append(("REPEATED_SUSPICIOUS_ATTEMPTS", "%d suspicious attempts in 24h" % account.suspicious_attempts_24h))
    if A is None: rc.append(("ACCOUNT_SIGNAL_UNKNOWN", "No account signal available. Recorded as UNKNOWN, not clean."))
    action = ACTIONS[band]
    if verification.state in (VerificationState.PENDING, VerificationState.UNAVAILABLE): action += " Re-run verification when the provider responds."
    action += " Any adverse decision needs human approval."
    return RiskAssessment(txn_id, score, conf, band, fraud_probability, {"M": round(M, 1), "V": V, "A": A},
                          verification.state.value, account.category.value, rc, action,
                          verification.is_simulation or account.is_simulation)