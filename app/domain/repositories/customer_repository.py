from abc import ABC, abstractmethod

from app.domain.entities.customer import Customer


class CustomerRepository(ABC):
    @abstractmethod
    def get(self, customer_id: int) -> Customer | None: ...

    @abstractmethod
    def exists(self, customer_id: int) -> bool: ...

    @abstractmethod
    def get_many(self, ids: list[int]) -> dict[int, Customer]: ...

    @abstractmethod
    def list_all(self) -> list[Customer]: ...

    @abstractmethod
    def list_without_transfers(self) -> list[Customer]: ...
