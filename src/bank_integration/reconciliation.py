"""Compare the merchant's record with the provider's record.
Mismatches are findings to investigate, never an automatic fraud verdict.
Missing or unavailable provider data gives severity=None so it can never raise a risk score."""
import asyncio
from dataclasses import dataclass, field
from typing import List, Optional
from .base import (MerchantRecord, PaymentStatus, RefundStatus, SettlementStatus, VerificationState,
                   ProviderUnavailable, PaymentProviderAdapter)

@dataclass(frozen=True)
class Finding:
    code: str; severity: int; message: str

@dataclass
class VerificationResult:
    reference_id: str
    state: VerificationState
    severity: Optional[int]
    findings: List[Finding] = field(default_factory=list)
    provider: str = ""
    is_simulation: bool = False
    settlement: Optional[SettlementStatus] = None
    refund: Optional[RefundStatus] = None
    note: str = ""

def _rupees(minor): return "%s%.2f" % ("INR ", minor / 100)

async def verify_transaction(adapter: PaymentProviderAdapter, m: MerchantRecord) -> VerificationResult:
    base = dict(reference_id=m.reference_id, provider=adapter.name, is_simulation=adapter.is_simulation)
    try:
        p = await adapter.verify_payment(m.reference_id)
        if p is None:
            f = Finding("REFERENCE_NOT_FOUND", 60, "Provider has no record of reference %s" % m.reference_id)
            return VerificationResult(state=VerificationState.MISMATCHED, severity=60, findings=[f], **base)
        settlement, refund = await asyncio.gather(adapter.get_settlement_status(m.reference_id),
                                                  adapter.get_refund_status(m.reference_id))
    except ProviderUnavailable as e:
        return VerificationResult(state=VerificationState.UNAVAILABLE, severity=None,
                                  note="Provider unavailable: %s. Not treated as fraud evidence." % e, **base)
    if p.status == PaymentStatus.PENDING:
        return VerificationResult(state=VerificationState.PENDING, severity=None, settlement=settlement, refund=refund,
                                  note="Provider reports the payment as still pending. Awaiting confirmation.", **base)
    fs: List[Finding] = []
    if p.reference_id != m.reference_id:
        fs.append(Finding("REFERENCE_MISMATCH", 80, "Reference differs: %s vs %s" % (m.reference_id, p.reference_id)))
    if p.currency != m.currency:
        fs.append(Finding("CURRENCY_MISMATCH", 80, "Currency differs: %s vs %s" % (m.currency, p.currency)))
    elif p.amount != m.amount:
        rel = abs(p.amount - m.amount) / max(p.amount, m.amount, 1)
        fs.append(Finding("AMOUNT_MISMATCH", min(100, round(40 + 60 * rel)),
                          "Merchant reports %s, provider reports %s" % (_rupees(m.amount), _rupees(p.amount))))
    if p.status != m.status:
        sev = 85 if (m.status == PaymentStatus.SUCCESS and p.status == PaymentStatus.FAILED) else 60
        fs.append(Finding("STATUS_MISMATCH", sev, "Merchant says %s, provider says %s" % (m.status.value, p.status.value)))
    if refund == RefundStatus.FULL and m.status == PaymentStatus.SUCCESS:
        fs.append(Finding("UNREPORTED_REVERSAL", 55, "Provider shows a full refund the merchant record does not reflect"))
    if not fs:
        return VerificationResult(state=VerificationState.MATCHED, severity=0, settlement=settlement, refund=refund, **base)
    return VerificationResult(state=VerificationState.MISMATCHED, severity=max(f.severity for f in fs),
                              findings=fs, settlement=settlement, refund=refund, **base)