from types import TracebackType
from typing import Self

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.application.interfaces.unit_of_work import UnitOfWork
from app.infrastructure.persistence.repositories.sqlalchemy_customer_repository import (
    SqlAlchemyCustomerRepository,
)
from app.infrastructure.persistence.repositories.sqlalchemy_outbox_repository import (
    SqlAlchemyOutboxRepository,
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
        self._session: Session | None = None

    @property
    def session(self) -> Session:
        if self._session is None:
            raise RuntimeError("UnitOfWork must be used inside a 'with' context manager.")
        return self._session

    def __enter__(self) -> Self:
        self._session = self._session_factory()
        self.transfers = SqlAlchemyTransferRepository(self.session)
        self.customers = SqlAlchemyCustomerRepository(self.session)
        self.recipients = SqlAlchemyRecipientRepository(self.session)
        self.outbox = SqlAlchemyOutboxRepository(self.session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._session is None:
            return
        try:
            self._session.rollback()  # no-op after commit(); undoes everything otherwise
        finally:
            self._session.close()
            self._session = None

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()

    def ping(self) -> None:
        self.session.execute(text("SELECT 1"))
