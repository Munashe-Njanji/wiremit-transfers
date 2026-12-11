from decimal import Decimal

import pytest

from app.domain.errors import InvalidAmountError
from app.domain.value_objects.currency import Currency
from app.domain.value_objects.money import Money


def test_rounds_half_up_to_two_places():
    assert Money(Decimal("2.005")).amount == Decimal("2.01")
    assert Money(Decimal("2.0001")).amount == Decimal("2.00")
    assert Money(Decimal("0.125")).amount == Decimal(
        "0.13"
    )  # banker's rounding would give 0.12


def test_rejects_float():
    with pytest.raises(InvalidAmountError):
        Money(100.5)
    with pytest.raises(InvalidAmountError):
        Money.from_input(100.5)


@pytest.mark.parametrize("bad", ["abc", "", "NaN", "Infinity", "10.001", None, True])
def test_from_input_rejects_bad_values(bad):
    with pytest.raises(InvalidAmountError):
        Money.from_input(bad)


def test_from_input_accepts_strings_ints_decimals():
    assert Money.from_input("10").amount == Decimal("10.00")
    assert Money.from_input(10).amount == Decimal("10.00")
    assert Money.from_input(Decimal("10.5")).amount == Decimal("10.50")


def test_arithmetic_and_equality():
    a, b = Money(Decimal("10.10")), Money(Decimal("0.20"))
    assert a + b == Money(Decimal("10.30"))
    assert a - b == Money(Decimal("9.90"))
    assert a > b and b < a and a >= a and b <= b
    assert Money(Decimal(1)) == Money(Decimal("1.00"))


def test_times_rounds_once():
    assert Money(Decimal("66.67")).times(Decimal("0.03")).amount == Decimal("2.00")


def test_str_format():
    assert str(Money(Decimal("1234.5"))) == "USD 1,234.50"
    assert Money(Decimal(1)).currency is Currency.USD
