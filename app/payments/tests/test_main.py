import uuid

from fastapi.testclient import TestClient

import main

client = TestClient(main.app)


def test_healthz_returns_ok():
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "payments"


def test_payment_is_approved(monkeypatch):
    monkeypatch.setattr(main, "FAILURE_RATE", 0.0)

    response = client.post("/payments", json={"order_id": "order-1", "amount": 150.0})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "approved"
    assert body["order_id"] == "order-1"
    assert body["amount"] == 150.0
    uuid.UUID(body["payment_id"])  # raises an error if it is not a valid UUID


def test_payment_fails_when_gateway_is_down(monkeypatch):
    monkeypatch.setattr(main, "FAILURE_RATE", 1.0)

    response = client.post("/payments", json={"order_id": "order-1", "amount": 150.0})

    assert response.status_code == 503


def test_payment_rejects_missing_amount():
    response = client.post("/payments", json={"order_id": "order-1"})

    assert response.status_code == 422


def test_metrics_count_requests():
    client.get("/healthz")

    response = client.get("/metrics", follow_redirects=False)

    assert response.status_code == 200
    assert 'http_requests_total{method="GET",path="/healthz",status="200"}' in response.text
