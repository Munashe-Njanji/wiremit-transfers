import hashlib
import json

from app.application.errors import ConflictError, InvalidTransferError
from app.application.interfaces.unit_of_work import UnitOfWork
from app.domain.entities.transfer import Transfer
from app.domain.errors import DomainError, DuplicateIdempotencyKeyError
from app.domain.policies.fee_policy import FeePolicy
from app.domain.value_objects.idempotency_key import Idenpotency_Key
from app.domain.value_objects.money import Money
from app.observability.metrics import (
    measure_transfer_duration,
    record_transfer_created,
    record_transfer_failed,
)
from app.observability.tracing import get_tracer, record_exception


def _request_hash(customer_id: int, recipient_id: int, amount: Money) -> str:
    canonical = json.dumps(
        {
            "customer_id": customer_id,
            "recipient_id": recipient_id,
            "amount": str(amount.amount),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def create_transfer(
    uow: UnitOfWork,
    policy: FeePolicy,
    customer_id: int,
    recipient_id: int,
    raw_amount: object,
    idempotency_key: str | None = None,
) -> tuple[Transfer, bool]:
    """Returns (transfer, replayed).  ``replayed`` is True when an earlier
    request with the same Idempotency-Key is returned instead of creating a new row."""
    tracer = get_tracer()
    with tracer.start_as_current_span("transfer.create") as span:
        # Only safe, non-sensitive attributes on spans.
        span.set_attribute("transfer.customer_id", customer_id)
        span.set_attribute("transfer.recipient_id", recipient_id)
        span.set_attribute("transfer.has_idempotency_key", idempotency_key is not None)

        try:
            amount = Money.from_input(raw_amount)
            policy.validate_amount(amount)
            key = (
                Idenpotency_Key(idempotency_key).value
                if idempotency_key is not None
                else None
            )
        except DomainError as exc:
            record_transfer_failed(type(exc).__name__)
            raise InvalidTransferError(str(exc)) from exc

        span.set_attribute("transfer.amount_usd", float(amount.amount))
        req_hash = _request_hash(customer_id, recipient_id, amount)

        with measure_transfer_duration("create"):
            try:
                result = _create(uow, policy, customer_id, recipient_id, amount, key, req_hash)
            except DuplicateIdempotencyKeyError:
                result = _create(
                    uow, policy, customer_id, recipient_id, amount, key, req_hash,
                    lookup_only=True,
                )

        transfer, replayed = result
        span.set_attribute("transfer.id", transfer.id or 0)
        span.set_attribute("transfer.replayed", replayed)
        if not replayed:
            record_transfer_created(transfer.status.value)
        return transfer, replayed


def _create(
    uow, policy, customer_id, recipient_id, amount, key, req_hash, lookup_only=False
):
    with uow:
        if not uow.customers.exists(customer_id):
            raise InvalidTransferError("Customer does not exist.")
        if uow.recipients.get_for_customer(recipient_id, customer_id) is None:
            raise InvalidTransferError(
                "Recipient does not exist or does not belong to this customer."
            )

        if key:
            existing = uow.transfers.find_by_idempotency_key(customer_id, key)
            if existing:
                if existing.request_hash != req_hash:
                    raise ConflictError(
                        "Idempotency-Key was already used with a different request."
                    )
                return existing, True
        if lookup_only:
            raise ConflictError(
                "Concurrent request with the same Idempotency-Key could not be resolved."
            )

        transfer = Transfer.create(
            customer_id,
            recipient_id,
            amount,
            policy,
            idempotency_key=key,
            request_hash=req_hash if key else None,
        )
        uow.transfers.add(transfer)
        uow.commit()
        return transfer, False
