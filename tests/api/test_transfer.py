def body(**kw):
    return {"customerId": 1, "recipientId": 1, "amount": "100.00", **kw}


def test_create_returns_201_with_fee_total_and_pending(client):
    r = client.post("/transfers", json=body())
    assert r.status_code == 201
    j = r.json()
    assert (j["amount"], j["fee"], j["total"], j["status"]) == ("100.00", "3.00", "103.00", "PENDING")
    assert j["customerId"] == 1 and j["recipientId"] == 1 and j["createdAt"] and j["cancelledAt"] is None


def test_create_via_numeric_json_amount(client):
    assert client.post("/transfers", json=body(amount=66.67)).json()["fee"] == "2.00"


def test_minimum_fee_boundary_66_67(client):
    assert client.post("/transfers", json=body(amount="66.67")).json()["fee"] == "2.00"


import pytest


@pytest.mark.parametrize("amount", ["9.99", "1000.01", "abc", "10.001", "-5", "0"])
def test_invalid_amount_returns_400_with_message(client, amount):
    r = client.post("/transfers", json=body(amount=amount))
    assert r.status_code == 400 and r.json()["detail"]


def test_missing_fields_return_400_not_422(client):
    r = client.post("/transfers", json={"customerId": 1})
    assert r.status_code == 400 and "recipientId" in r.json()["detail"]


def test_unknown_customer_400(client):
    r = client.post("/transfers", json=body(customerId=99))
    assert r.status_code == 400 and "Customer" in r.json()["detail"]


def test_recipient_must_belong_to_customer_400(client):
    r = client.post("/transfers", json=body(recipientId=2))
    assert r.status_code == 400 and "belong" in r.json()["detail"]


def test_get_transfer_and_404(client):
    tid = client.post("/transfers", json=body()).json()["id"]
    assert client.get(f"/transfers/{tid}").json()["id"] == tid
    r = client.get("/transfers/999")
    assert r.status_code == 404 and r.json()["detail"] == "Transfer not found."


def test_cancel_then_409(client):
    tid = client.post("/transfers", json=body()).json()["id"]
    r = client.patch(f"/transfers/{tid}/cancel")
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED" and r.json()["cancelledAt"]
    assert client.patch(f"/transfers/{tid}/cancel").status_code == 409
    assert client.patch("/transfers/999/cancel").status_code == 404


def test_post_cancel_alias_under_api_prefix(client):
    tid = client.post("/api/transfers", json=body()).json()["id"]
    assert client.post(f"/api/transfers/{tid}/cancel").json()["status"] == "CANCELLED"


def test_customer_history_newest_first_and_filter(client):
    a = client.post("/transfers", json=body(amount="20.00")).json()["id"]
    b = client.post("/transfers", json=body(amount="30.00")).json()["id"]
    client.patch(f"/transfers/{a}/cancel")
    ids = [t["id"] for t in client.get("/customers/1/transfers").json()]
    assert ids == [b, a]
    assert [t["id"] for t in client.get("/customers/1/transfers?status=CANCELLED").json()] == [a]
    assert client.get("/customers/1/transfers?status=BOGUS").status_code == 400
    assert client.get("/customers/99/transfers").status_code == 404


def test_idempotency_header(client):
    h = {"Idempotency-Key": "abc"}
    first = client.post("/transfers", json=body(), headers=h)
    again = client.post("/transfers", json=body(), headers=h)
    assert first.json()["id"] == again.json()["id"] and again.headers["Idempotent-Replayed"] == "true"
    assert client.post("/transfers", json=body(amount="200.00"), headers=h).status_code == 409


def test_fee_preview(client):
    assert client.get("/fee-preview?amount=100").json() == {"amount": "100.00", "fee": "3.00", "total": "103.00"}
    assert client.get("/fee-preview?amount=5").status_code == 400


def test_openapi_documents_endpoints(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/health", "/transfers", "/transfers/{transfer_id}", "/transfers/{transfer_id}/cancel", "/customers/{customer_id}/transfers"):
        assert p in paths
