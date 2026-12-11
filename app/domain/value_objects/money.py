from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.domain.errors import InvalidAmountError
from app.domain.value_objects.currency import Currency

CENT = Decimal("0.01")


@dataclass(frozen=True)
class Money:
    """Immutable monetary amount. Decimal only; floats are rejected outright.

    The constructor rounds to cents with ROUND_HALF_UP, so every Money in the
    system has exactly two decimal places. Use ``Money.from_input`` for
    untrusted input: it refuses more than two decimal places instead of
    silently rounding what a user typed.
    """

    amount: Decimal
    currency: Currency = Currency.USD

    def __post_init__(self) -> None:
        if isinstance(self.amount, (float, bool)) or not isinstance(
            self.amount, (Decimal, int)
        ):
            raise InvalidAmountError("Amount must be a Decimal, never a float.")

        value = Decimal(self.amount)
        if not value.is_finite():
            raise InvalidAmountError("Value must be finite.")
        object.__setattr__(self, "amount", value.quantize(CENT, rounding=ROUND_HALF_UP))
        object.__setattr__(self, "currency", Currency(self.currency))

    @classmethod
    def from_input(cls, value: object, currency: Currency = Currency.USD) -> "Money":
        if value is None or isinstance(value, (bool, float)):
            raise InvalidAmountError(
                "Amount must be a valid decimal number given as a string or Decimal."
            )
        try:
            parsed = (
                value if isinstance(value, Decimal) else Decimal(str(value).strip())
            )
        except (InvalidOperation, ValueError):
            raise InvalidAmountError("Amount must be a valid decimal number.")
        if not parsed.is_finite():
            raise InvalidAmountError("Amount must be a valid decimal number.")
        if parsed != parsed.quantize(CENT, rounding=ROUND_HALF_UP):
            raise InvalidAmountError("Amount must have no more than 2 decimal places.")
        return cls(parsed, currency)

    def _check(self, other: "Money") -> None:
        if not isinstance(other, Money):
            raise TypeError("Operand must be Money.")
        if other.currency != self.currency:
            raise InvalidAmountError("Currency mismatch.")

    def __add__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self.amount - other.amount, self.currency)


    def times(self, factor: Decimal) -> "Money":
        """Multiply by a Decimal factor, rounding once at the end."""
        if not isinstance(factor, Decimal):
            raise TypeError("Factor must be a Decimal.")
        return Money(self.amount * factor, self.currency)

    def __lt__(self, other: "Money") -> bool:
        self._check(other)
        return self.amount < other.amount

    def __le__(self, other: "Money") -> bool:
        self._check(other)
        return self.amount <= other.amount

    def __gt__(self, other: "Money") -> bool:
        self._check(other)
        return self.amount > other.amount

    def __ge__(self, other: "Money") -> bool:
        self._check(other)
        return self.amount >= other.amount

    def __str__(self) -> str:
        return f"{self.currency.value} {self.amount:,.2f}"

