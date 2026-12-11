from decimal import Decimal

import pytest

from app.application.errors import ConflictError, InvalidTransferError, NotFoundError
from app.domain.enums.transfer_status import TransferStatus


def test_create_success_persists_and_commits(service, store):
    t, replayed = service.create_transfer(1, 1, "100.00")
    assert not replayed and t.id == 1
    assert (t.fee.amount, t.total.amount, t.status) == (Decimal("3.00"), Decimal("103.00"), TransferStatus.PENDING)
    assert store.commits == 1 and 1 in store.transfers


def test_missing_customer(service, store):
    with pytest.raises(InvalidTransferError, match="Customer does not exist"):
        service.create_transfer(99, 1, "100.00")
    assert store.transfers == {} and store.commits == 0


def test_missing_recipient_and_wrong_owner(service):
    with pytest.raises(InvalidTransferError, match="Recipient"):
        service.create_transfer(1, 99, "100.00")
    with pytest.raises(InvalidTransferError, match="belong"):
        service.create_transfer(1, 2, "100.00")  # recipient 2 belongs to customer 2


@pytest.mark.parametrize("amount", ["9.99", "1000.01", "abc", "10.001", None])
def test_invalid_amounts(service, amount):
    with pytest.raises(InvalidTransferError):
        service.create_transfer(1, 1, amount)


def test_get_transfer(service):
    t, _ = service.create_transfer(1, 1, "50.00")
    assert service.get_transfer(t.id).fee.amount == Decimal("2.00")
    with pytest.raises(NotFoundError):
        service.get_transfer(404)


def test_cancel_and_invalid_cancel(service):
    t, _ = service.create_transfer(1, 1, "50.00")
    cancelled = service.cancel_transfer(t.id)
    assert cancelled.status is TransferStatus.CANCELLED and cancelled.cancelled_at is not None
    with pytest.raises(ConflictError):
        service.cancel_transfer(t.id)
    with pytest.raises(NotFoundError):
        service.cancel_transfer(404)


def test_customer_history_newest_first_and_status_filter(service):
    a, _ = service.create_transfer(1, 1, "20.00")
    b, _ = service.create_transfer(1, 1, "30.00")
    service.cancel_transfer(a.id)
    assert [t.id for t in service.list_customer_transfers(1)] == [b.id, a.id]
    assert [t.id for t in service.list_customer_transfers(1, TransferStatus.CANCELLED)] == [a.id]
    assert service.list_customer_transfers(3) == []
    with pytest.raises(NotFoundError):
        service.list_customer_transfers(99)


def test_idempotent_replay_and_conflict(service, store):
    first, r1 = service.create_transfer(1, 1, "100.00", "key-1")
    again, r2 = service.create_transfer(1, 1, "100.00", "key-1")
    assert (r1, r2) == (False, True) and first.id == again.id and len(store.transfers) == 1
    with pytest.raises(ConflictError):
        service.create_transfer(1, 1, "200.00", "key-1")


def test_blank_idempotency_key_rejected(service):
    with pytest.raises(InvalidTransferError):
        service.create_transfer(1, 1, "100.00", "   ")


def test_dashboard_uses_real_data(service):
    service.create_transfer(1, 1, "100.00")
    d = service.dashboard()
    assert d["summary"]["total_count"] == 1 and d["summary"]["by_status"]["PENDING"]["count"] == 1
    assert len(d["recent"]) == 1


def test_customers_without_transfers(service):
    service.create_transfer(1, 1, "100.00")
    assert [c.id for c in service.customers_without_transfers()] == [2, 3]
