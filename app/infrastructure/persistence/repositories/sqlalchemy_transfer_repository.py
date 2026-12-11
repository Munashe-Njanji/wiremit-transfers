from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities.transfer import Transfer
from app.domain.enums.transfer_status import TransferStatus
from app.domain.errors import DuplicateIdempotencyKeyError
from app.domain.repositories.transfer_repository import (
    TransferFilter,
    TransferRepository,
)
from app.infrastructure.persistence.mappers import transfer_mapper
from app.infrastructure.persistence.models import TransferModel

_NEWEST_FIRST = (TransferModel.created_at.desc(), TransferModel.id.desc())

# Map public sort names to ORM columns (whitelist — never interpolated into SQL).
_SORT_COLUMNS = {
    "created_at": TransferModel.created_at,
    "amount": TransferModel.amount,
    "total": TransferModel.total,
    "updated_at": TransferModel.updated_at,
}


class SqlAlchemyTransferRepository(TransferRepository):
    """Never commits: the Unit of Work owns the transaction."""

    def __init__(self, session: Session) -> None:
        self._s = session

    # ------------------------------------------------------------------ write

    def add(self, transfer: Transfer) -> Transfer:
        model = transfer_mapper.apply_to_model(transfer, TransferModel())
        self._s.add(model)
        try:
            self._s.flush()  # assigns identity; still inside the open transaction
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

    # ------------------------------------------------------------------ read

    def find_by_idempotency_key(self, customer_id: int, key: str) -> Transfer | None:
        m = self._s.scalar(
            select(TransferModel).where(
                TransferModel.customer_id == customer_id,
                TransferModel.idempotency_key == key,
            )
        )
        return transfer_mapper.to_domain(m) if m else None

    def list_for_customer(
        self,
        customer_id: int,
        status: TransferStatus | None = None,
    ) -> list[Transfer]:
        stmt = select(TransferModel).where(TransferModel.customer_id == customer_id)
        if status:
            stmt = stmt.where(TransferModel.status == status.value)
        return [
            transfer_mapper.to_domain(m)
            for m in self._s.scalars(stmt.order_by(*_NEWEST_FIRST))
        ]

    def list_all(
        self,
        status: TransferStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Transfer]:
        stmt = select(TransferModel)
        if status:
            stmt = stmt.where(TransferModel.status == status.value)
        stmt = stmt.order_by(*_NEWEST_FIRST).limit(limit).offset(offset)
        return [transfer_mapper.to_domain(m) for m in self._s.scalars(stmt)]

    def filtered(
        self,
        f: TransferFilter,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Transfer]:
        stmt = self._apply_filter(select(TransferModel), f)
        col = _SORT_COLUMNS[f.sort_by]
        order = col.desc() if f.sort_desc else col.asc()
        # Always append id as a unique tie-breaker so pagination is stable.
        stmt = stmt.order_by(order, TransferModel.id.desc()).limit(limit).offset(offset)
        return [transfer_mapper.to_domain(m) for m in self._s.scalars(stmt)]

    def count(self, status: TransferStatus | None = None) -> int:
        stmt = select(func.count()).select_from(TransferModel)
        if status:
            stmt = stmt.where(TransferModel.status == status.value)
        return self._s.scalar(stmt) or 0

    def count_filtered(self, f: TransferFilter) -> int:
        stmt = self._apply_filter(
            select(func.count()).select_from(TransferModel), f
        )
        return self._s.scalar(stmt) or 0

    def list_pending_older_than(self, age: timedelta) -> list[Transfer]:
        cutoff = datetime.now(timezone.utc) - age
        stmt = (
            select(TransferModel)
            .where(
                TransferModel.status == "PENDING",
                TransferModel.created_at < cutoff,
            )
            .order_by(TransferModel.created_at)
        )
        return [transfer_mapper.to_domain(m) for m in self._s.scalars(stmt)]

    def summary(self) -> dict:
        rows = self._s.execute(
            select(
                TransferModel.status,
                func.count(),
                func.coalesce(func.sum(TransferModel.amount), 0),
                func.coalesce(func.sum(TransferModel.fee), 0),
            ).group_by(TransferModel.status)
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

    # ------------------------------------------------------------------ helpers

    def _apply_filter(self, stmt, f: TransferFilter):
        """Translate a TransferFilter into WHERE clauses. Never interpolates
        user strings into SQL — all values go through bound parameters."""
        if f.status is not None:
            stmt = stmt.where(TransferModel.status == f.status.value)
        if f.recipient_id is not None:
            stmt = stmt.where(TransferModel.recipient_id == f.recipient_id)
        if f.created_after is not None:
            stmt = stmt.where(TransferModel.created_at >= f.created_after)
        if f.created_before is not None:
            stmt = stmt.where(TransferModel.created_at < f.created_before)
        if f.min_amount is not None:
            stmt = stmt.where(TransferModel.amount >= f.min_amount)
        if f.max_amount is not None:
            stmt = stmt.where(TransferModel.amount <= f.max_amount)
        return stmt
