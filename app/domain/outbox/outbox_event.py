"""Domain-level outbox event value object.

Outbox events are created by use cases inside a Unit of Work transaction.
They describe a completed business change — not an HTTP request or a future
intention — and are designed to be idempotent on the consumer side.

Sensitive data (email addresses, account references, idempotency keys) must
never appear in the payload.
"""
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum


class OutboxStatus(str, Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"


@dataclass
class OutboxEvent:
    aggregate_type: str
    aggregate_id: str
    event_type: str
    payload: dict
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: OutboxStatus = OutboxStatus.PENDING
    attempt_count: int = 0
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_attempted_at: datetime | None = None
    processed_at: datetime | None = None
    next_retry_at: datetime | None = None
    error_detail: str | None = None
    id: int | None = None

    def payload_json(self) -> str:
        return json.dumps(self.payload, sort_keys=True, separators=(",", ":"))

    # ---------------------------------------------------------------- factories

    @classmethod
    def transfer_created(cls, transfer_id: int, customer_id: int, status: str) -> "OutboxEvent":
        """Create a transfer.created event.  Only non-sensitive fields included."""
        return cls(
            aggregate_type="transfer",
            aggregate_id=str(transfer_id),
            event_type="transfer.created",
            payload={
                "transfer_id": transfer_id,
                "customer_id": customer_id,
                "status": status,
            },
        )

    @classmethod
    def transfer_cancelled(cls, transfer_id: int, customer_id: int) -> "OutboxEvent":
        return cls(
            aggregate_type="transfer",
            aggregate_id=str(transfer_id),
            event_type="transfer.cancelled",
            payload={
                "transfer_id": transfer_id,
                "customer_id": customer_id,
            },
        )

    @classmethod
    def transfer_status_changed(
        cls,
        transfer_id: int,
        customer_id: int,
        previous_status: str,
        new_status: str,
    ) -> "OutboxEvent":
        return cls(
            aggregate_type="transfer",
            aggregate_id=str(transfer_id),
            event_type="transfer.status_changed",
            payload={
                "transfer_id": transfer_id,
                "customer_id": customer_id,
                "previous_status": previous_status,
                "new_status": new_status,
            },
        )
