"""Abstract outbox repository — part of the domain layer."""
from abc import ABC, abstractmethod
from datetime import datetime

from app.domain.outbox.outbox_event import OutboxEvent


class OutboxRepository(ABC):
    @abstractmethod
    def add(self, event: OutboxEvent) -> None:
        """Stage a new event within the current unit of work transaction."""

    @abstractmethod
    def fetch_eligible(self, batch_size: int = 10) -> list[OutboxEvent]:
        """Return up to ``batch_size`` PENDING/FAILED events whose
        ``next_retry_at`` is in the past (or NULL), locking them with
        FOR UPDATE SKIP LOCKED so concurrent workers don't double-process."""

    @abstractmethod
    def mark_processing(self, event: OutboxEvent, now: datetime) -> None:
        """Set status=PROCESSING before the handler runs."""

    @abstractmethod
    def mark_processed(self, event: OutboxEvent, now: datetime) -> None:
        """Set status=PROCESSED; also sets processed_at."""

    @abstractmethod
    def mark_failed(
        self,
        event: OutboxEvent,
        error_detail: str,
        next_retry_at: datetime | None,
        now: datetime,
    ) -> None:
        """Record a failed attempt.  next_retry_at=None means no more retries."""
