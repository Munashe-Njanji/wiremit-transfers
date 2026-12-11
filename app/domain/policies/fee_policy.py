from decimal import Decimal

from app.domain.errors import InvalidAmountError
from app.domain.value_objects.money import Money


class FeePolicy:
    def __init__(
            self,
            rate: Decimal = Decimal("0.03"),
            min_fee: Money = Money(Decimal("2.00")),
            min_amount: Money = Money(Decimal("10.00")),
            max_amount: Money = Money(Decimal("1000.00")),
    ) -> None:
        self.__rate = rate
        self.__min_fee = min_fee
        self.__min_amount = min_amount
        self.__max_amount = max_amount

    def validate_amount(self, amount: Money) -> None:
        if amount < self.__min_amount or amount > self.__max_amount:
            raise InvalidAmountError("Amount must be between USD 10.00 and USD 1,000.00.")


    def fee_for(self, amount: Money) -> Money:
        self.validate_amount(amount)
        fee = amount.times(self.__rate)  # rounded once, ROUND_HALF_UP
        return max(fee, self.__min_fee)

    def total_for(self, amount: Money) -> Money:
        return amount + self.fee_for(amount)



DEFAULT_POLICY = FeePolicy()


def calculate_fee(amount: object) -> Decimal:
    """Convenience wrapper: accepts str/int/Decimal, returns the fee as Decimal."""
    return DEFAULT_POLICY.fee_for(Money.from_input(amount)).amount
