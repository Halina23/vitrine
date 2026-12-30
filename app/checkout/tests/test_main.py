import httpx
from fastapi.testclient import TestClient

import main

client = TestClient(main.app)


def fake_payments_response(status_code, body=None):
    """Build a response like the one payments would send, without any network call."""
    request = httpx.Request("POST", f"{main.PAYMENTS_URL}/payments")
    return httpx.Response(status_code, json=body or {}, request=request)


def test_healthz_does_not_call_payments(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("healthz must not call payments")

    monkeypatch.setattr(main.PAYMENTS, "post", fail_if_called)

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json()["service"] == "checkout"


def test_home_shows_cart_total():
    response = client.get("/")

    assert response.status_code == 200
    assert "R$ 150.00" in response.text


def test_checkout_succeeds_when_payment_is_approved(monkeypatch):
    def approved(*args, **kwargs):
        return fake_payments_response(200, {"payment_id": "pay-123", "status": "approved"})

    monkeypatch.setattr(main.PAYMENTS, "post", approved)

    response = client.post("/checkout")

    assert response.status_code == 200
    assert "pay-123 approved" in response.text


def test_checkout_returns_502_when_payments_fails(monkeypatch):
    def unavailable(*args, **kwargs):
        return fake_payments_response(503, {"detail": "payment gateway unavailable"})

    monkeypatch.setattr(main.PAYMENTS, "post", unavailable)

    response = client.post("/checkout")

    assert response.status_code == 502
    assert "HTTPStatusError" in response.text


def test_checkout_returns_502_when_payments_times_out(monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("payments took too long")

    monkeypatch.setattr(main.PAYMENTS, "post", timeout)

    response = client.post("/checkout")

    assert response.status_code == 502
    assert "ReadTimeout" in response.text


def test_home_shows_how_the_store_is_deployed():
    response = client.get("/")

    assert "deployed by Argo CD" in response.text


def test_metrics_count_requests():
    client.get("/healthz")

    response = client.get("/metrics", follow_redirects=False)

    assert response.status_code == 200
    assert 'http_requests_total{method="GET",path="/healthz",status="200"}' in response.text
