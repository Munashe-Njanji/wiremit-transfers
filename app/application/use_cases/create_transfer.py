import hashlib
import json

from app.application.errors import ConflictError, InvalidTransferError
from app.application.interfaces.unit_of_work import UnitOfWork
from app.domain.entities.transfer import Transfer
from app.domain.errors import DomainError, DuplicateIdempotencyKeyError
from app.domain.outbox.outbox_event import OutboxEvent
from app.domain.policies.fee_policy import FeePolicy
from app.domain.value_objects.idempotency_key import Idenpotency_Key
from app.domain.value_objects.money import Money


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
    """Returns (transfer, replayed). ``replayed`` is True when an earlier
    request with the same Idempotency-Key is returned instead of creating a new row."""
    try:
        amount = Money.from_input(raw_amount)
        policy.validate_amount(amount)
        key = (
            Idenpotency_Key(idempotency_key).value
            if idempotency_key is not None
            else None
        )
    except DomainError as exc:
        raise InvalidTransferError(str(exc)) from exc

    req_hash = _request_hash(customer_id, recipient_id, amount)

    try:
        return _create(uow, policy, customer_id, recipient_id, amount, key, req_hash)
    except DuplicateIdempotencyKeyError:
        # A concurrent request with the same key won the race (the unique
        # constraint decided). Re-enter with a fresh session and replay it.
        return _create(
            uow,
            policy,
            customer_id,
            recipient_id,
            amount,
            key,
            req_hash,
            lookup_only=True,
        )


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
        # Outbox event persisted in the same transaction — atomicity guaranteed.
        uow.outbox.add(
            OutboxEvent.transfer_created(transfer.id, customer_id, transfer.status.value)
        )
        uow.commit()
        return transfer, False
