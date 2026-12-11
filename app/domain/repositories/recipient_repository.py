from abc import ABC, abstractmethod

from app.domain.entities.recipient import Recipient


class RecipientRepository(ABC):
    @abstractmethod
    def get(self, recipient_id: int) -> Recipient | None: ...

    @abstractmethod
    def exists(self, recipient_id: int) -> bool: ...

    @abstractmethod
    def get_for_customer(self, recipient_id: int, customer_id: int) -> Recipient | None:
        """Return the recipient only if it belongs to that customer."""

    @abstractmethod
    def get_many(self, ids: list[int]) -> dict[int, Recipient]: ...

    @abstractmethod
    def list_all(self) -> list[Recipient]: ...
