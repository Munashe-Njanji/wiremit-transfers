from typing import Self

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.application.interfaces.unit_of_work import UnitOfWork
from app.infrastructure.persistence.repositories.sqlalchemy_customer_repository import (
    SqlAlchemyCustomerRepository,
)
from app.infrastructure.persistence.repositories.sqlalchemy_recipient_repository import (
    SqlAlchemyRecipientRepository,
)
from app.infrastructure.persistence.repositories.sqlalchemy_transfer_repository import (
    SqlAlchemyTransferRepository,
)


class SqlAlchemyUnitOfWork(UnitOfWork):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self.session: Session | None = None

    def __enter__(self) -> Self:
        self.session = self._session_factory()
        self.transfers = SqlAlchemyTransferRepository(self.session)
        self.customers = SqlAlchemyCustomerRepository(self.session)
        self.recipients = SqlAlchemyRecipientRepository(self.session)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            self.session.rollback()  # no-op after commit(); undoes everything otherwise
        finally:
            self.session.close()

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()

    def ping(self) -> None:
        self.session.execute(text("SELECT 1"))
