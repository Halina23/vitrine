import asyncio
import os
import random
import uuid

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

APP_VERSION = os.getenv("APP_VERSION", "0.1.0")
LATENCY_MS = int(os.getenv("LATENCY_MS", "0"))
FAILURE_RATE = float(os.getenv("FAILURE_RATE", "0"))

app = FastAPI(title="payments")


class PaymentRequest(BaseModel):
    order_id: str
    amount: float


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "payments", "version": APP_VERSION}


@app.post("/payments")
async def create_payment(payment: PaymentRequest):
    if LATENCY_MS > 0:
        await asyncio.sleep(LATENCY_MS / 1000)
    if random.random() < FAILURE_RATE:
        raise HTTPException(status_code=503, detail="payment gateway unavailable")
    return {
        "payment_id": str(uuid.uuid4()),
        "order_id": payment.order_id,
        "amount": payment.amount,
        "status": "approved",
    }
