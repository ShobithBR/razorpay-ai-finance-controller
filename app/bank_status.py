"""Simulated bank / account-holder status check.
No real bank or provider is contacted. Results are generated from the customer ID so the same customer always gets the same answer."""
import hashlib
from dataclasses import dataclass

# state: (label, severity, what to do)
STATES = {
    "ACTIVE": ("Active", "ok", "Account is active. Continue the normal risk checks."),
    "BANK_BLOCKED": ("Blocked by bank", "high", "The bank has blocked this account. Hold the payment and ask the customer to contact their bank."),
    "USER_BLOCKED": ("Blocked by account holder", "high", "The account holder blocked this card or account. A payment on it is suspicious. Hold it and verify with the customer."),
    "FROZEN": ("Temporarily frozen (bank review)", "medium", "The bank has paused this account for review. Ask for another payment method or wait for the bank."),
}
KEYS = list(STATES)


@dataclass
class BankStatus:
    customer_id: str
    state: str
    label: str
    severity: str  # ok | medium | high
    message: str
    source: str = "Simulated bank (no real bank or provider connected)"
    is_simulation: bool = True


def check_account(customer_id, force=None):
    """Return the simulated bank status. force=<state key> is for demos."""
    if force in STATES:
        state = force
    else:
        n = int(hashlib.sha256(str(customer_id).encode()).hexdigest(), 16) % 100
        state = "ACTIVE" if n < 80 else "BANK_BLOCKED" if n < 88 else "USER_BLOCKED" if n < 95 else "FROZEN"
    label, sev, msg = STATES[state]
    return BankStatus(str(customer_id), state, label, sev, msg)


def render_panel(customer_ids):
    """Streamlit panel for the Investigation Center. Call inside a tab."""
    import streamlit as st
    st.markdown("Checks whether the customer's bank has **blocked** the account, or the **account holder** has blocked it. "
                "**Simulated:** no real bank is contacted.")
    if not customer_ids:
        st.info("No customers to check.")
        return
    c1, c2 = st.columns(2)
    cid = c1.selectbox("Customer", customer_ids)
    labels = {"Automatic (from customer ID)": None, **{v[0]: k for k, v in STATES.items()}}
    pick = c2.selectbox("Demo override", list(labels))
    res = check_account(cid, labels[pick])
    box = {"ok": st.success, "medium": st.warning, "high": st.error}[res.severity]
    box(f"**{res.label}**: {res.message}")
    st.caption(f"Source: {res.source}. This is a status signal for investigation, not a fraud verdict.")