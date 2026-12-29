import asyncio
import os
import random
import time
import uuid

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel

APP_VERSION = os.getenv("APP_VERSION", "0.1.0")
LATENCY_MS = int(os.getenv("LATENCY_MS", "0"))
FAILURE_RATE = float(os.getenv("FAILURE_RATE", "0"))

app = FastAPI(title="payments")

REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests handled, by method, route and status code.",
    ["method", "path", "status"],
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "Time to handle an HTTP request, by method and route.",
    ["method", "path"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)


@app.middleware("http")
async def record_metrics(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    path = route.path if route else "unmatched"
    REQUESTS.labels(request.method, path, str(response.status_code)).inc()
    LATENCY.labels(request.method, path).observe(time.perf_counter() - start)
    return response


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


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
