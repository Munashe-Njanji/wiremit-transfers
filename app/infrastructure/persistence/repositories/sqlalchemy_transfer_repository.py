from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities.transfer import Transfer
from app.domain.enums.transfer_status import TransferStatus
from app.domain.errors import DuplicateIdempotencyKeyError
from app.domain.repositories.transfer_repository import TransferRepository
from app.infrastructure.persistence.mappers import transfer_mapper
from app.infrastructure.persistence.models import TransferModel

_NEWEST_FIRST = (TransferModel.created_at.desc(), TransferModel.id.desc())


class SqlAlchemyTransferRepository(TransferRepository):
    """Never commits: the Unit of Work owns the transaction."""

    def __init__(self, session: Session) -> None:
        self._s = session

    def add(self, transfer: Transfer) -> Transfer:
        model = transfer_mapper.apply_to_model(transfer, TransferModel())
        self._s.add(model)
        try:
            self._s.flush()  # assigns the identity id; still inside the open transaction
        except IntegrityError as exc:
            if "uq_transfer_idempotency" in str(exc.orig):
                raise DuplicateIdempotencyKeyError("Duplicate idempotency key.") from exc
            raise
        transfer.id = model.id
        return transfer

    def get(self, transfer_id: int, for_update: bool = False) -> Transfer | None:
        stmt = select(TransferModel).where(TransferModel.id == transfer_id)
        if for_update:
            stmt = stmt.with_for_update()
        m = self._s.scalar(stmt)
        return transfer_mapper.to_domain(m) if m else None

    def save(self, transfer: Transfer) -> None:
        m = self._s.get(TransferModel, transfer.id)
        if m is None:
            raise LookupError(f"Transfer {transfer.id} does not exist.")
        transfer_mapper.apply_to_model(transfer, m)
        self._s.flush()

    def find_by_idempotency_key(self, customer_id: int, key: str) -> Transfer | None:
        m = self._s.scalar(
            select(TransferModel).where(TransferModel.customer_id == customer_id, TransferModel.idempotency_key == key)
        )
        return transfer_mapper.to_domain(m) if m else None

    def list_for_customer(self, customer_id: int, status: TransferStatus | None = None) -> list[Transfer]:
        stmt = select(TransferModel).where(TransferModel.customer_id == customer_id)
        if status:
            stmt = stmt.where(TransferModel.status == status.value)
        return [transfer_mapper.to_domain(m) for m in self._s.scalars(stmt.order_by(*_NEWEST_FIRST))]

    def list_all(self, status: TransferStatus | None = None, limit: int = 20, offset: int = 0) -> list[Transfer]:
        stmt = select(TransferModel)
        if status:
            stmt = stmt.where(TransferModel.status == status.value)
        stmt = stmt.order_by(*_NEWEST_FIRST).limit(limit).offset(offset)
        return [transfer_mapper.to_domain(m) for m in self._s.scalars(stmt)]

    def count(self, status: TransferStatus | None = None) -> int:
        stmt = select(func.count()).select_from(TransferModel)
        if status:
            stmt = stmt.where(TransferModel.status == status.value)
        return self._s.scalar(stmt) or 0

    def list_pending_older_than(self, age: timedelta) -> list[Transfer]:
        cutoff = datetime.now(timezone.utc) - age
        stmt = (
            select(TransferModel)
            .where(TransferModel.status == "PENDING", TransferModel.created_at < cutoff)
            .order_by(TransferModel.created_at)
        )
        return [transfer_mapper.to_domain(m) for m in self._s.scalars(stmt)]

    def summary(self) -> dict:
        rows = self._s.execute(
            select(TransferModel.status, func.count(), func.coalesce(func.sum(TransferModel.amount), 0),
                   func.coalesce(func.sum(TransferModel.fee), 0)).group_by(TransferModel.status)
        ).all()
        by_status = {s.value: {"count": 0, "amount": 0, "fees": 0} for s in TransferStatus}
        for status, n, amount, fees in rows:
            by_status[status] = {"count": n, "amount": amount, "fees": fees}
        return {
            "by_status": by_status,
            "total_count": sum(v["count"] for v in by_status.values()),
            "total_amount": sum(v["amount"] for v in by_status.values()),
            "total_fees": sum(v["fees"] for v in by_status.values()),
        }
