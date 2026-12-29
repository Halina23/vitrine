import os
import uuid

import httpx
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

APP_VERSION = os.getenv("APP_VERSION", "0.1.0")
PAYMENTS_URL = os.getenv("PAYMENTS_URL", "http://payments:8000")
PAYMENTS_TIMEOUT_S = float(os.getenv("PAYMENTS_TIMEOUT_S", "2"))
CART_TOTAL = 150.00

app = FastAPI(title="checkout")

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
        response = httpx.post(
            f"{PAYMENTS_URL}/payments",
            json={"order_id": order_id, "amount": CART_TOTAL},
            timeout=PAYMENTS_TIMEOUT_S,
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        message = f"Payment failed ({type(error).__name__}). Please try again."
        return HTMLResponse(RESULT.format(message=message), status_code=502)
    payment = response.json()
    message = f"Order {order_id} paid: payment {payment['payment_id']} {payment['status']}."
    return RESULT.format(message=message)
