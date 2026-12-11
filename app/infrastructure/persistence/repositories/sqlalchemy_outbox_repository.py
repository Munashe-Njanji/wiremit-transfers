"""SQLAlchemy implementation of OutboxRepository."""
import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.outbox.outbox_event import OutboxEvent, OutboxStatus
from app.domain.outbox.outbox_repository import OutboxRepository
from app.infrastructure.persistence.models.outbox_model import OutboxEventModel

_ELIGIBLE_STATUSES = (OutboxStatus.PENDING.value, OutboxStatus.FAILED.value)


def _to_domain(m: OutboxEventModel) -> OutboxEvent:
    return OutboxEvent(
        id=m.id,
        event_id=m.event_id,
        aggregate_type=m.aggregate_type,
        aggregate_id=m.aggregate_id,
        event_type=m.event_type,
        payload=json.loads(m.payload),
        status=OutboxStatus(m.status),
        attempt_count=m.attempt_count,
        created_at=m.created_at,
        last_attempted_at=m.last_attempted_at,
        processed_at=m.processed_at,
        next_retry_at=m.next_retry_at,
        error_detail=m.error_detail,
    )


def _apply(event: OutboxEvent, m: OutboxEventModel) -> OutboxEventModel:
    m.event_id = event.event_id
    m.aggregate_type = event.aggregate_type
    m.aggregate_id = event.aggregate_id
    m.event_type = event.event_type
    m.payload = event.payload_json()
    m.status = event.status.value
    m.attempt_count = event.attempt_count
    m.created_at = event.created_at
    m.last_attempted_at = event.last_attempted_at
    m.processed_at = event.processed_at
    m.next_retry_at = event.next_retry_at
    m.error_detail = event.error_detail
    return m


class SqlAlchemyOutboxRepository(OutboxRepository):
    def __init__(self, session: Session) -> None:
        self._s = session

    def add(self, event: OutboxEvent) -> None:
        self._s.add(_apply(event, OutboxEventModel()))
        self._s.flush()

    def fetch_eligible(self, batch_size: int = 10) -> list[OutboxEvent]:
        from sqlalchemy import or_

        stmt = (
            select(OutboxEventModel)
            .where(
                OutboxEventModel.status.in_(_ELIGIBLE_STATUSES),
                or_(
                    OutboxEventModel.next_retry_at.is_(None),
                    OutboxEventModel.next_retry_at <= datetime.utcnow(),
                ),
            )
            .order_by(OutboxEventModel.created_at)
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
        return [_to_domain(m) for m in self._s.scalars(stmt)]

    def mark_processing(self, event: OutboxEvent, now: datetime) -> None:
        m = self._s.get(OutboxEventModel, event.id)
        if m:
            m.status = OutboxStatus.PROCESSING.value
            m.last_attempted_at = now
            m.attempt_count += 1
            self._s.flush()

    def mark_processed(self, event: OutboxEvent, now: datetime) -> None:
        m = self._s.get(OutboxEventModel, event.id)
        if m:
            m.status = OutboxStatus.PROCESSED.value
            m.processed_at = now
            m.next_retry_at = None
            self._s.flush()

    def mark_failed(
        self,
        event: OutboxEvent,
        error_detail: str,
        next_retry_at: datetime | None,
        now: datetime,
    ) -> None:
        m = self._s.get(OutboxEventModel, event.id)
        if m:
            m.status = OutboxStatus.FAILED.value
            m.error_detail = error_detail[:255]
            m.next_retry_at = next_retry_at
            self._s.flush()
