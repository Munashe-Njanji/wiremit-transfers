from abc import ABC, abstractmethod

from app.domain.outbox.outbox_repository import OutboxRepository
from app.domain.repositories.customer_repository import CustomerRepository
from app.domain.repositories.recipient_repository import RecipientRepository
from app.domain.repositories.transfer_repository import TransferRepository


class UnitOfWork(ABC):
    """Owns the transaction boundary. Repositories never commit on their own.

    ``with uow:`` opens a session; leaving the block without ``commit()``
    rolls everything back, so a failure mid-operation cannot leave partial writes.
    """

    transfers: TransferRepository
    customers: CustomerRepository
    recipients: RecipientRepository
    outbox: OutboxRepository


    @abstractmethod
    def __enter__(self) -> "UnitOfWork": ...

    @abstractmethod
    def __exit__(self, exc_type, exc, tb) -> None: ...

    @abstractmethod
    def commit(self) -> None: ...

    @abstractmethod
    def rollback(self) -> None: ...

    @abstractmethod
    def ping(self) -> None:
        """Raise if the database cannot be reached."""


