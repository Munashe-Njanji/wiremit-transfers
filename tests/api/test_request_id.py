"""Tests for request ID middleware and error response consistency."""


def test_request_id_header_echoed_on_success(client):
    r = client.get("/health", headers={"X-Request-ID": "my-id-123"})
    assert r.headers.get("X-Request-ID") == "my-id-123"


def test_request_id_generated_when_absent(client):
    r = client.get("/health")
    assert "X-Request-ID" in r.headers
    assert len(r.headers["X-Request-ID"]) > 0


def test_error_response_includes_request_id(client):
    r = client.get("/transfers/9999")
    assert r.status_code == 404
    body = r.json()
    assert "detail" in body
    assert "requestId" in body
    assert body["requestId"] is not None


def test_caller_supplied_request_id_in_error_body(client):
    r = client.get("/transfers/9999", headers={"X-Request-ID": "trace-abc"})
    assert r.json()["requestId"] == "trace-abc"


def test_400_error_includes_request_id(client):
    r = client.post("/transfers", json={"customerId": 1})
    assert r.status_code == 400
    assert r.json()["requestId"] is not None


def test_409_error_includes_request_id(client):
    client.post("/transfers", json={"customerId": 1, "recipientId": 1, "amount": "100.00"},
                headers={"Idempotency-Key": "k1"})
    # Different amount with same key → 409
    r = client.post("/transfers", json={"customerId": 1, "recipientId": 1, "amount": "200.00"},
                    headers={"Idempotency-Key": "k1"})
    assert r.status_code == 409
    assert r.json()["requestId"] is not None
