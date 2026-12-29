"""Account-risk adapter interface. Accounts are identified by an opaque token only.
Anything the provider does not tell us is UNKNOWN. UNKNOWN never counts as clean or as suspicious."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Optional

class RiskCategory(str, Enum):
    LOW = "low"; MEDIUM = "medium"; HIGH = "high"; UNKNOWN = "unknown"

class AuthOutcome(str, Enum):
    SUCCESS = "success"; FAILED = "failed"; UNKNOWN = "unknown"

class Tri(str, Enum):
    YES = "yes"; NO = "no"; UNKNOWN = "unknown"

class SignalsUnavailable(Exception):
    """Provider could not supply signals. Treated as UNKNOWN, not as a risk result."""

@dataclass(frozen=True)
class AccountSignals:
    account_token: str
    category: RiskCategory = RiskCategory.UNKNOWN
    auth_outcome: AuthOutcome = AuthOutcome.UNKNOWN
    confirmed_fraud: Tri = Tri.UNKNOWN
    suspicious_attempts_24h: Optional[int] = None
    source: str = ""
    is_simulation: bool = False

class AccountRiskAdapter(ABC):
    name = "base"; is_simulation = False
    @abstractmethod
    async def get_risk_signals(self, account_token: str) -> AccountSignals: ...