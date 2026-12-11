from app.domain.entities.transfer import Transfer
from app.domain.enums.transfer_status import TransferStatus
from app.domain.value_objects.money import Money
from app.infrastructure.persistence.models.transfer_model import TransferModel


def to_domain(m: TransferModel) -> Transfer:
    return Transfer(
        id=m.id,
        customer_id=m.customer_id,
        recipient_id=m.recipient_id,
        amount=Money(m.amount),
        fee=Money(m.fee),
        status=TransferStatus(m.status),
        created_at=m.created_at,
        updated_at=m.updated_at,
        cancelled_at=m.cancelled_at,
        idempotency_key=m.idempotency_key,
        request_hash=m.request_hash.strip() if m.request_hash else None,
    )


def apply_to_model(t: Transfer, m: TransferModel) -> TransferModel:
    """Copy domain state onto an ORM row (used for both insert and update)."""
    m.customer_id = t.customer_id
    m.recipient_id = t.recipient_id
    m.amount = t.amount.amount
    m.fee = t.fee.amount
    m.total = t.total.amount
    m.status = t.status.value
    m.created_at = t.created_at
    m.updated_at = t.updated_at
    m.cancelled_at = t.cancelled_at
    m.idempotency_key = t.idempotency_key
    m.request_hash = t.request_hash
    return m
