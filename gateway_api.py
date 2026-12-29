"""FastAPI wrapper around ingest.process_webhook.
Install:  py -m pip install fastapi uvicorn
Run:      py -m uvicorn gateway_api:app --port 8000"""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import ingest

app = FastAPI(title="MerchantShield payment webhook")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/webhook/payments")
async def payments(request: Request):
    body = await request.body()
    code, obj = ingest.process_webhook(body, request.headers.get("x-signature", ""), request.headers.get("x-timestamp", ""))
    return JSONResponse(obj, status_code=code)