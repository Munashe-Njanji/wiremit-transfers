from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.domain.entities.transfer import Transfer
from app.domain.enums.transfer_status import TransferStatus
from app.domain.errors import InvalidAmountError, InvalidTransitionError
from app.domain.value_objects.money import Money


def make(amount="100.00"):
    return Transfer.create(1, 1, Money(Decimal(amount)))


def test_create_computes_fee_total_and_starts_pending():
    t = make("100.00")
    assert (t.fee.amount, t.total.amount, t.status) == (
        Decimal("3.00"),
        Decimal("103.00"),
        TransferStatus.PENDING,
    )
    assert t.cancelled_at is None and t.created_at == t.updated_at


def test_create_rejects_out_of_range():
    with pytest.raises(InvalidAmountError):
        make("9.99")


def test_cancel_changes_status_and_timestamps_together():
    t = make()
    when = datetime(2026, 12, 1, tzinfo=UTC)
    t.cancel(now=when)
    assert (
        t.status is TransferStatus.CANCELLED
        and t.cancelled_at == when
        and t.updated_at == when
    )


@pytest.mark.parametrize("terminal", ["cancel", "mark_paid", "mark_failed"])
def test_no_transition_out_of_a_final_state(terminal):
    for first in ("cancel", "mark_paid", "mark_failed"):
        t = make()
        getattr(t, first)()
        before = (t.status, t.updated_at, t.cancelled_at)
        with pytest.raises(InvalidTransitionError):
            getattr(t, terminal)()
        assert (
            t.status,
            t.updated_at,
            t.cancelled_at,
        ) == before  # failed transition changes nothing


def test_paid_and_failed_do_not_set_cancelled_at():
    a, b = make(), make()
    a.mark_paid()
    b.mark_failed()
    assert a.status is TransferStatus.PAID and b.status is TransferStatus.FAILED
    assert a.cancelled_at is None and b.cancelled_at is None
