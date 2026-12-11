from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from app.domain.entities.transfer import Transfer
from app.domain.enums.transfer_status import TransferStatus

_ALLOWED_SORT = frozenset({"created_at", "amount", "total", "updated_at"})


@dataclass(frozen=True)
class TransferFilter:
    """Value object that carries all optional filter + sort parameters.

    Every attribute is optional.  The repository implementation is
    responsible for translating these into SQL predicates; nothing from the
    HTTP layer ever reaches the SQL builder directly.
    """

    status: TransferStatus | None = None
    recipient_id: int | None = None
    created_after: date | None = None
    created_before: date | None = None
    min_amount: Decimal | None = None
    max_amount: Decimal | None = None
    sort_by: str = "created_at"
    sort_desc: bool = True

    def __post_init__(self) -> None:
        if self.sort_by not in _ALLOWED_SORT:
            raise ValueError(
                f"sort_by must be one of: {', '.join(sorted(_ALLOWED_SORT))}."
            )

    @property
    def is_empty(self) -> bool:
        return all(
            v is None
            for v in (
                self.status,
                self.recipient_id,
                self.created_after,
                self.created_before,
                self.min_amount,
                self.max_amount,
            )
        )


class TransferRepository(ABC):
    @abstractmethod
    def add(self, transfer: Transfer) -> Transfer:
        """Stage a new transfer; the returned entity has its id assigned."""

    @abstractmethod
    def get(self, transfer_id: int, for_update: bool = False) -> Transfer | None: ...

    @abstractmethod
    def save(self, transfer: Transfer) -> None:
        """Persist changes to an existing transfer."""

    @abstractmethod
    def find_by_idempotency_key(self, customer_id: int, key: str) -> Transfer | None: ...

    @abstractmethod
    def list_for_customer(
        self,
        customer_id: int,
        status: TransferStatus | None = None,
    ) -> list[Transfer]:
        """Newest first; customer-scoped."""

    @abstractmethod
    def list_all(
        self,
        status: TransferStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Transfer]:
        """Newest first (legacy signature kept for backward compat with service layer)."""

    @abstractmethod
    def filtered(
        self,
        f: TransferFilter,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Transfer]:
        """Apply rich filter + pagination; delegates ordering to the filter."""

    @abstractmethod
    def count(self, status: TransferStatus | None = None) -> int: ...

    @abstractmethod
    def count_filtered(self, f: TransferFilter) -> int:
        """Return the total matching a filter (without limit/offset)."""

    @abstractmethod
    def list_pending_older_than(self, age: timedelta) -> list[Transfer]: ...

    @abstractmethod
    def summary(self) -> dict:
        """Counts per status plus amount/fee totals, computed from real rows."""
