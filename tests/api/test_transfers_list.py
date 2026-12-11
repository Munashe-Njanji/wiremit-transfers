"""Tests for GET /transfers — pagination, filtering, sorting."""
from decimal import Decimal


def _create(client, amount="100.00", customer_id=1, recipient_id=1):
    r = client.post(
        "/transfers",
        json={"customerId": customer_id, "recipientId": recipient_id, "amount": amount},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_empty_collection_returns_paginated_envelope(client):
    r = client.get("/transfers")
    assert r.status_code == 200
    j = r.json()
    assert j["data"] == []
    assert j["pagination"]["total"] == 0
    assert j["pagination"]["has_more"] is False


def test_pagination_meta_reflects_total_and_has_more(client):
    for _ in range(5):
        _create(client)
    r = client.get("/transfers?limit=2&offset=0")
    assert r.status_code == 200
    p = r.json()["pagination"]
    assert p["total"] == 5
    assert p["limit"] == 2
    assert p["offset"] == 0
    assert p["has_more"] is True


def test_last_page_has_more_false(client):
    for _ in range(3):
        _create(client)
    r = client.get("/transfers?limit=2&offset=2")
    p = r.json()["pagination"]
    assert p["has_more"] is False
    assert len(r.json()["data"]) == 1


def test_offset_beyond_total_returns_empty_data(client):
    _create(client)
    r = client.get("/transfers?offset=999")
    assert r.status_code == 200
    assert r.json()["data"] == []
    assert r.json()["pagination"]["total"] == 1


def test_filter_by_status(client):
    t = _create(client)
    client.patch(f"/transfers/{t['id']}/cancel")
    _create(client)
    r = client.get("/transfers?status=CANCELLED")
    assert r.status_code == 200
    items = r.json()["data"]
    assert len(items) == 1
    assert items[0]["status"] == "CANCELLED"
    assert r.json()["pagination"]["total"] == 1


def test_filter_by_recipient_id(client):
    _create(client, recipient_id=1)
    # recipient 2 belongs to customer 2 — use customer 2
    r = client.get("/transfers?recipientId=1")
    assert r.status_code == 200
    for item in r.json()["data"]:
        assert item["recipientId"] == 1


def test_filter_by_min_max_amount(client):
    _create(client, amount="50.00")
    _create(client, amount="200.00")
    _create(client, amount="500.00")
    r = client.get("/transfers?minAmount=100&maxAmount=300")
    assert r.status_code == 200
    amounts = [Decimal(item["amount"]) for item in r.json()["data"]]
    assert all(Decimal("100") <= a <= Decimal("300") for a in amounts)
    assert r.json()["pagination"]["total"] == 1


def test_invalid_limit_returns_400(client):
    assert client.get("/transfers?limit=0").status_code == 400
    assert client.get("/transfers?limit=101").status_code == 400


def test_invalid_offset_returns_400(client):
    assert client.get("/transfers?offset=-1").status_code == 400


def test_invalid_sort_by_returns_400(client):
    assert client.get("/transfers?sortBy=injected_column").status_code == 400


def test_valid_sort_by_amount(client):
    _create(client, amount="300.00")
    _create(client, amount="100.00")
    r = client.get("/transfers?sortBy=amount&sortDesc=false")
    assert r.status_code == 200
    amounts = [Decimal(item["amount"]) for item in r.json()["data"]]
    assert amounts == sorted(amounts)


def test_pagination_and_filter_work_together(client):
    for _ in range(4):
        _create(client)
    # cancel two
    ids = [item["id"] for item in client.get("/transfers").json()["data"]]
    client.patch(f"/transfers/{ids[0]}/cancel")
    client.patch(f"/transfers/{ids[1]}/cancel")

    r = client.get("/transfers?status=PENDING&limit=1&offset=0")
    assert r.status_code == 200
    assert r.json()["pagination"]["total"] == 2
    assert len(r.json()["data"]) == 1
