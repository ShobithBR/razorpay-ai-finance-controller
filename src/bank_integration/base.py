"""Common types and the adapter interface every provider must implement.
Amounts are integers in minor units (paise) so there is no floating-point rounding."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Optional

class PaymentStatus(str, Enum):
    SUCCESS = "success"; FAILED = "failed"; PENDING = "pending"

class SettlementStatus(str, Enum):
    SETTLED = "settled"; PENDING = "pending"; NOT_APPLICABLE = "not_applicable"

class RefundStatus(str, Enum):
    NONE = "none"; PARTIAL = "partial"; FULL = "full"

class VerificationState(str, Enum):
    MATCHED = "matched"; MISMATCHED = "mismatched"; PENDING = "pending"; UNAVAILABLE = "unavailable"

class ProviderUnavailable(Exception):
    """The provider could not be reached or did not answer. This is NOT evidence of fraud."""

@dataclass(frozen=True)
class MerchantRecord:
    reference_id: str
    amount: int
    currency: str
    status: PaymentStatus

@dataclass(frozen=True)
class ProviderPayment:
    reference_id: str
    amount: int
    currency: str
    status: PaymentStatus
    source: str
    is_simulation: bool

class PaymentProviderAdapter(ABC):
    name: str = "base"
    is_simulation: bool = False

    @abstractmethod
    async def verify_payment(self, reference_id: str) -> Optional[ProviderPayment]:
        """Return the provider's record, or None if the provider has no such reference.
        Raise ProviderUnavailable if the provider cannot answer."""

    @abstractmethod
    async def get_payment_status(self, reference_id: str) -> PaymentStatus: ...

    @abstractmethod
    async def get_settlement_status(self, reference_id: str) -> SettlementStatus: ...

    @abstractmethod
    async def get_refund_status(self, reference_id: str) -> RefundStatus: ...