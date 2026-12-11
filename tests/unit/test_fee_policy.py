from decimal import Decimal

import pytest

from app.domain.errors import InvalidAmountError
from app.domain.policies.fee_policy import FeePolicy, calculate_fee
from app.domain.value_objects.money import Money


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        ("10.00", "2.00"),
        ("50.00", "2.00"),
        ("66.67", "2.00"),  # 3% = 2.0001 -> 2.00
        ("100.00", "3.00"),
        ("1000.00", "30.00"),
    ],
)
def test_brief_expected_results(amount, expected):
    assert calculate_fee(amount) == Decimal(expected)


def test_minimum_fee_applies_below_threshold():
    assert calculate_fee("66.00") == Decimal("2.00")  # 3% = 1.98 -> minimum 2.00


def test_rounds_half_up_at_the_boundary():
    assert calculate_fee("83.50") == Decimal(
        "2.51"
    )  # 2.505 -> 2.51 (round() would give 2.5 / 2)


def test_rate_is_three_percent_not_thirty():
    assert calculate_fee("500.00") == Decimal("15.00")


@pytest.mark.parametrize("amount", ["9.99", "1000.01", "0", "-5", "10.001", "abc"])
def test_out_of_range_or_malformed_rejected(amount):
    with pytest.raises(InvalidAmountError):
        calculate_fee(amount)


def test_total_is_amount_plus_fee():
    assert FeePolicy().total_for(Money(Decimal(100))).amount == Decimal("103.00")
