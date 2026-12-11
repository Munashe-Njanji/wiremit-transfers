from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.entities.customer import Customer
from app.domain.repositories.customer_repository import CustomerRepository
from app.infrastructure.persistence.mappers import customer_mapper
from app.infrastructure.persistence.models import CustomerModel, TransferModel


class SqlAlchemyCustomerRepository(CustomerRepository):
    def __init__(self, session: Session) -> None:
        self._s = session

    def get(self, customer_id: int) -> Customer | None:
        m = self._s.get(CustomerModel, customer_id)
        return customer_mapper.to_domain(m) if m else None

    def exists(self, customer_id: int) -> bool:
        return self._s.scalar(select(CustomerModel.id).where(CustomerModel.id == customer_id)) is not None

    def get_many(self, ids: list[int]) -> dict[int, Customer]:
        if not ids:
            return {}
        rows = self._s.scalars(select(CustomerModel).where(CustomerModel.id.in_(ids)))
        return {m.id: customer_mapper.to_domain(m) for m in rows}

    def list_all(self) -> list[Customer]:
        return [customer_mapper.to_domain(m) for m in self._s.scalars(select(CustomerModel).order_by(CustomerModel.id))]

    def list_without_transfers(self) -> list[Customer]:
        has_transfer = select(TransferModel.id).where(TransferModel.customer_id == CustomerModel.id).exists()
        stmt = select(CustomerModel).where(~has_transfer).order_by(CustomerModel.id)
        return [customer_mapper.to_domain(m) for m in self._s.scalars(stmt)]
