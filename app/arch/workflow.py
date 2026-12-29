"""Workflow definition (presentation data). Code references are verified against the real scan."""
from .scanner import find_function

BLUE, RED, GREEN = "#3B82F6", "#EF4444", "#22C55E"

# status: implemented | simulated | planned
STAGES = [
    dict(id="source", label="Transaction Source", icon="1", color=BLUE, status="implemented",
         purpose="Where transactions enter the system.",
         subs=[("Historical CSV (gen_data.py)", "implemented"), ("Uploaded CSV", "implemented"),
               ("Simulated transaction events", "simulated"), ("Signed webhook receiver (simulated sender)", "simulated"),
               ("Live payment gateway ingestion", "planned")],
         input="CSV file, simulated events", processing="Read the data into a table",
         output="Raw transaction table", refs=[("engine", "load"), ("engine", "stream_batch")]),
    dict(id="validate", label="Data Validation", icon="2", color=GREEN, status="implemented",
         purpose="Reject or repair bad data before it reaches the model.",
         subs=[("Required column checks", "implemented"), ("Missing-value handling", "implemented"),
               ("Duplicate transaction detection", "implemented"), ("Invalid amount checks", "implemented")],
         input="Raw transaction table", processing="Column, missing, duplicate and amount checks",
         output="Clean table + list of issues", refs=[("engine", "validate")]),
    dict(id="model", label="ML Prediction Engine", icon="3", color=RED, status="implemented",
         purpose="Estimate how likely each transaction is to be fraud.",
         subs=[("Logistic Regression", "implemented"), ("Fraud probability calculation", "implemented"),
               ("Feature-based explanation", "implemented")],
         input="Clean transaction table", processing="Model predicts fraud probability",
         output="Probability per transaction", refs=[("engine", "select_model"), ("engine", "explain")]),
    dict(id="score", label="Risk Scoring", icon="4", color=RED, status="implemented",
         purpose="Turn probabilities into a 0-100 score and a rank.",
         subs=[("Probability to 0-100 score", "implemented"), ("Rank transactions", "implemented"),
               ("High / Medium / Low by review capacity", "implemented")],
         input="Probability per transaction", processing="Scale, rank, assign risk bands",
         output="Ranked list with risk bands", refs=[("engine", "score_df"), ("engine", "band_of")]),
    dict(id="prioritise", label="Risk Prioritisation", icon="5", color=RED, status="implemented",
         purpose="Decide which transactions a person should look at first.",
         subs=[("Review queue = top % by score (review capacity)", "implemented")],
         input="Ranked list + review capacity", processing="Take the top share as the review queue",
         output="Review queue", refs=[]),
    dict(id="invest", label="Investigation & Alerts", icon="6", color=RED, status="implemented",
         purpose="People review risky transactions and record decisions.",
         subs=[("Open cases", "implemented"), ("Reviewer notes", "implemented"), ("Status updates", "implemented"),
               ("Audit logs", "implemented"), ("Fraud spike alerts", "implemented"),
               ("Simulated payment verification", "simulated"), ("Simulated account-risk checks", "simulated"),
               ("Simulated bank block check (bank / account holder)", "simulated")],
         input="Review queue", processing="Case management in SQLite, simulated checks",
         output="Cases, notes, statuses, audit log", refs=[("store", "open_case"), ("store", "set_status"), ("store", "add_note"), ("engine", "spike_table"), ("reconciliation", "verify_transaction"), ("bank_status", "check_account")]),
    dict(id="dash", label="Merchant Dashboard", icon="7", color=BLUE, status="implemented",
         purpose="One place to see everything.",
         subs=[], input="Scores, cases, metrics", processing="Streamlit pages and charts",
         output="Interactive dashboard", refs=[]),
]


def build_workflow(scan, dashboard_pages=None):
    nodes, links = [], []
    for i, s in enumerate(STAGES):
        refs = []
        for mod, fn in s["refs"]:
            n = find_function(scan, mod, fn)
            refs.append({"module": mod, "function": fn, "found": bool(n),
                         "path": n["path"] if n else None, "line": n["line"] if n else None})
        subs = list(s["subs"])
        if s["id"] == "dash" and dashboard_pages:
            subs = [(p, "implemented") for p in dashboard_pages]
        nodes.append({**{k: s[k] for k in ("id", "label", "icon", "color", "status", "purpose", "input", "processing", "output")},
                      "kind": "stage", "col": i, "subs": [{"name": a, "status": b} for a, b in subs], "refs": refs})
        if i:
            links.append({"source": STAGES[i - 1]["id"], "target": s["id"], "kind": "flow",
                          "risk": s["color"] == RED, "count": 1, "detail": [STAGES[i - 1]["output"]], "lines": []})
    return {"nodes": nodes, "links": links}