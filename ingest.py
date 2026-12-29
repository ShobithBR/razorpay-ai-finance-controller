"""Payment-event webhook logic: signature check, validation, scoring, storage.
Run a no-install receiver with:  py ingest.py serve      (or use gateway_api.py with FastAPI)"""
import hashlib, hmac, json, os, sys, time
import pandas as pd
import engine, store

SECRET_ENV = "MS_WEBHOOK_SECRET"
MAX_BODY = 100_000
TOLERANCE = 300
_state = {}

def sign(secret, ts, body):
    return hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()

def verify(secret, body, signature, ts, tolerance=TOLERANCE, now=None):
    try:
        ts_i = int(ts)
    except (TypeError, ValueError):
        return False
    if abs((now or time.time()) - ts_i) > tolerance:
        return False
    return hmac.compare_digest(sign(secret, ts_i, body), signature or "")

def _bundle():
    if "b" not in _state:
        b = engine.select_model()
        _, te = engine.split(engine.load())
        scores = engine.score_df(b["model"], te)["risk_score"]
        _state["b"] = b
        _state["cutoff"] = float(scores.iloc[max(1, int(len(scores) * 0.10)) - 1])
    return _state["b"], _state["cutoff"]

def process_webhook(body, signature, ts):
    """Returns (http_status, json_dict)."""
    secret = os.environ.get(SECRET_ENV, "")
    if not secret:
        return 503, {"status": "error", "detail": f"{SECRET_ENV} is not set on the server."}
    if len(body) > MAX_BODY:
        return 413, {"status": "error", "detail": "Payload too large."}
    if not verify(secret, body, signature, ts):
        return 401, {"status": "error", "detail": "Invalid or expired signature."}
    try:
        payload = json.loads(body)
        assert isinstance(payload, dict)
    except Exception:
        return 400, {"status": "error", "detail": "Body must be a JSON object."}
    event_id = str(payload.get("event_id", "")).strip()
    if not event_id or len(event_id) > 100:
        return 400, {"status": "error", "detail": "event_id is required."}
    df, issues = engine.validate(pd.DataFrame([payload]))
    if df is None:
        return 422, {"status": "rejected", "detail": issues}
    b, cutoff = _bundle()
    row = engine.score_only(b["model"], df).iloc[0]
    rec = {"event_id": event_id, "received_at": store._now(), "transaction_id": row["transaction_id"],
           "customer_id": row["customer_id"], "amount": float(row["amount"]), "payment_method": row["payment_method"],
           "transaction_time": str(row["transaction_time"]),
           "customer_age_days": float(row["customer_age_days"]), "transactions_last_hour": float(row["transactions_last_hour"]),
           "failed_attempts": float(row["failed_attempts"]), "location_change": int(row["location_change"]),
           "new_device": int(row["new_device"]), "risk_score": float(row["risk_score"]),
           "alert": int(row["risk_score"] >= cutoff)}
    if not store.insert_event(rec):
        return 200, {"status": "duplicate", "event_id": event_id}
    return 200, {"status": "scored", "event_id": event_id, "risk_score": rec["risk_score"], "alert": bool(rec["alert"])}

def serve(port=8000):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    class H(BaseHTTPRequestHandler):
        def _send(self, code, obj):
            data = json.dumps(obj).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
        def do_GET(self):
            self._send(200 if self.path == "/health" else 404, {"status": "ok"} if self.path == "/health" else {"detail": "not found"})
        def do_POST(self):
            if self.path != "/webhook/payments":
                return self._send(404, {"detail": "not found"})
            n = int(self.headers.get("Content-Length", 0))
            if n > MAX_BODY:
                return self._send(413, {"status": "error", "detail": "Payload too large."})
            code, obj = process_webhook(self.rfile.read(n), self.headers.get("X-Signature", ""), self.headers.get("X-Timestamp", ""))
            self._send(code, obj)
        def log_message(self, *a):
            pass
    print(f"Webhook receiver listening on http://127.0.0.1:{port}/webhook/payments  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        serve(int(sys.argv[2]) if len(sys.argv) > 2 else 8000)
    else:
        print("Usage: py ingest.py serve [port]")