from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.entities.recipient import Recipient
from app.domain.repositories.recipient_repository import RecipientRepository
from app.infrastructure.persistence.mappers import recipient_mapper
from app.infrastructure.persistence.models import RecipientModel


class SqlAlchemyRecipientRepository(RecipientRepository):
    def __init__(self, session: Session) -> None:
        self._s = session

    def get(self, recipient_id: int) -> Recipient | None:
        m = self._s.get(RecipientModel, recipient_id)
        return recipient_mapper.to_domain(m) if m else None

    def exists(self, recipient_id: int) -> bool:
        return self._s.scalar(select(RecipientModel.id).where(RecipientModel.id == recipient_id)) is not None

    def get_for_customer(self, recipient_id: int, customer_id: int) -> Recipient | None:
        m = self._s.scalar(
            select(RecipientModel).where(RecipientModel.id == recipient_id, RecipientModel.customer_id == customer_id)
        )
        return recipient_mapper.to_domain(m) if m else None

    def get_many(self, ids: list[int]) -> dict[int, Recipient]:
        if not ids:
            return {}
        rows = self._s.scalars(select(RecipientModel).where(RecipientModel.id.in_(ids)))
        return {m.id: recipient_mapper.to_domain(m) for m in rows}

    def list_all(self) -> list[Recipient]:
        return [recipient_mapper.to_domain(m) for m in self._s.scalars(select(RecipientModel).order_by(RecipientModel.id))]
