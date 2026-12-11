from dataclasses import dataclass
from datetime import UTC, datetime

from app.domain.enums.transfer_status import TransferStatus
from app.domain.errors import InvalidTransitionError
from app.domain.policies.fee_policy import DEFAULT_POLICY, FeePolicy
from app.domain.value_objects.money import Money


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Transfer:
    """Transfer aggregate. All lifecycle changes go through its methods so
    status and timestamps can never disagree."""

    customer_id: int
    recipient_id: int
    amount: Money
    fee: Money
    status: TransferStatus
    created_at: datetime
    updated_at: datetime
    cancelled_at: datetime | None = None
    idempotency_key: str | None = None
    request_hash: str | None = None
    id: int | None = None

    @classmethod
    def create(
        cls,
        customer_id: int,
        recipient_id: int,
        amount: Money,
        policy: FeePolicy = DEFAULT_POLICY,
        idempotency_key: str | None = None,
        request_hash: str | None = None,
        now: datetime | None = None,
    ) -> "Transfer":
        fee = policy.fee_for(amount)  # also validates the amount range
        ts = now or _now()
        return cls(
            customer_id=customer_id,
            recipient_id=recipient_id,
            amount=amount,
            fee=fee,
            status=TransferStatus.PENDING,
            created_at=ts,
            updated_at=ts,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )

    @property
    def total(self) -> Money:
        return self.amount + self.fee

    def _transition(self, target: TransferStatus, now: datetime | None) -> datetime:
        if self.status is not TransferStatus.PENDING:
            raise InvalidTransitionError(
                f"Only PENDING transfers can become {target.value}; this transfer is {self.status.value}."
            )
        ts = now or _now()
        self.status = target
        self.updated_at = ts
        return ts

    def cancel(self, now: datetime | None = None) -> None:
        if self.status is not TransferStatus.PENDING:
            raise InvalidTransitionError("Only PENDING transfers can be cancelled.")
        self.cancelled_at = self._transition(TransferStatus.CANCELLED, now)

    def mark_paid(self, now: datetime | None = None) -> None:
        self._transition(TransferStatus.PAID, now)

    def mark_failed(self, now: datetime | None = None) -> None:
        self._transition(TransferStatus.FAILED, now)
