"""SIMULATED payment gateway: sends signed synthetic events to the webhook receiver.
Usage:  py simulate_gateway.py [count] [--bad]     (--bad also sends one badly signed event to show rejection)"""
import json, os, sys, time, uuid, urllib.request, urllib.error
import pandas as pd
import engine, ingest

URL = os.environ.get("MS_WEBHOOK_URL", "http://127.0.0.1:8000/webhook/payments")

def post(body, sig, ts):
    req = urllib.request.Request(URL, data=body, method="POST",
                                 headers={"Content-Type": "application/json", "X-Signature": sig, "X-Timestamp": str(ts)})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")

if __name__ == "__main__":
    secret = os.environ.get(ingest.SECRET_ENV, "")
    if not secret:
        sys.exit(f"Set {ingest.SECRET_ENV} first, e.g.  $env:{ingest.SECRET_ENV}='choose-a-long-random-secret'")
    n = int(next((a for a in sys.argv[1:] if a.isdigit()), 20))
    batch = engine.stream_batch(n, pd.Timestamp.now().floor("s"), int(time.time()) % 100000, 0)
    sent = alerts = 0
    for _, r in batch.iterrows():
        rec = {k: (v.isoformat() if hasattr(v, "isoformat") else (v.item() if hasattr(v, "item") else v)) for k, v in r.items()}
        rec["event_id"] = "evt_" + uuid.uuid4().hex[:12]
        body = json.dumps(rec).encode(); ts = int(time.time())
        code, obj = post(body, ingest.sign(secret, ts, body), ts)
        sent += 1; alerts += bool(obj.get("alert"))
        print(code, obj)
    if "--bad" in sys.argv:
        body = b'{"event_id":"evt_bad"}'
        print("bad signature ->", post(body, "0" * 64, int(time.time())))
    print(f"sent {sent} simulated events, {alerts} alerts")