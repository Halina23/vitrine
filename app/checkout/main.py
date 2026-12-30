import os
import time
import uuid

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

APP_VERSION = os.getenv("APP_VERSION", "0.1.0")
PAYMENTS_URL = os.getenv("PAYMENTS_URL", "http://payments:8000")
PAYMENTS_TIMEOUT_S = float(os.getenv("PAYMENTS_TIMEOUT_S", "2"))
CART_TOTAL = 150.00

# One client for the whole process: it keeps connections to payments open and reuses them
PAYMENTS = httpx.Client(base_url=PAYMENTS_URL, timeout=PAYMENTS_TIMEOUT_S)

app = FastAPI(title="checkout")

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

PAGE = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Vitrine</title></head>
<body style="font-family: sans-serif; max-width: 480px; margin: 40px auto;">
  <h1>Vitrine</h1>
  <p>Your cart: 1 item, total R$ {total:.2f}</p>
  <form method="post" action="/checkout"><button type="submit">Place order</button></form>
  <p style="color: gray;">checkout {version} - deployed by Argo CD</p>
</body>
</html>"""

RESULT = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Vitrine</title></head>
<body style="font-family: sans-serif; max-width: 480px; margin: 40px auto;">
  <h1>Vitrine</h1>
  <p>{message}</p>
  <p><a href="/">Back to the store</a></p>
</body>
</html>"""


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "checkout", "version": APP_VERSION}


@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE.format(total=CART_TOTAL, version=APP_VERSION)


@app.post("/checkout", response_class=HTMLResponse)
def place_order():
    order_id = str(uuid.uuid4())
    try:
        response = PAYMENTS.post(
            "/payments",
            json={"order_id": order_id, "amount": CART_TOTAL},
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        message = f"Payment failed ({type(error).__name__}). Please try again."
        return HTMLResponse(RESULT.format(message=message), status_code=502)
    payment = response.json()
    message = f"Order {order_id} paid: payment {payment['payment_id']} {payment['status']}."
    return RESULT.format(message=message)
