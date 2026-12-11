from abc import ABC, abstractmethod
from datetime import timedelta

from app.domain.entities.transfer import Transfer
from app.domain.enums.transfer_status import TransferStatus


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
    def list_for_customer(self, customer_id: int, status: TransferStatus | None = None) -> list[Transfer]:
        """Newest first."""

    @abstractmethod
    def list_all(self, status: TransferStatus | None = None, limit: int = 20, offset: int = 0) -> list[Transfer]:
        """Newest first."""

    @abstractmethod
    def count(self, status: TransferStatus | None = None) -> int: ...

    @abstractmethod
    def list_pending_older_than(self, age: timedelta) -> list[Transfer]: ...

    @abstractmethod
    def summary(self) -> dict:
        """Counts per status plus amount/fee totals, computed from real rows."""
