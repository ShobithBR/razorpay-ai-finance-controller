from .scoring import RiskAssessment, WEIGHTS

def explain(a: RiskAssessment) -> str:
    names = {"M": "Merchant/model risk", "V": "Verification risk", "A": "Account risk"}
    out = ["Transaction %s: %s review priority" % (a.transaction_id, a.priority),
           "Score: %s/100 (confidence %d%% of evidence available)" % ("n/a" if a.score is None else a.score, a.confidence * 100)]
    for k in "MVA":
        v = a.components[k]
        out.append("  %s: %s  (weight %d%%)" % (names[k], "unknown, left out" if v is None else v, WEIGHTS[k] * 100))
    out.append("Evidence:"); out += ["  - [%s] %s" % rc for rc in a.reason_codes] or ["  - none"]
    out.append("Recommended action: " + a.recommended_action)
    if a.uses_simulated_inputs: out.append("NOTE: inputs include SIMULATED provider/account data.")
    return "\n".join(out)