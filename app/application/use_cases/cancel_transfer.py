from app.application.errors import ConflictError, NotFoundError
from app.application.interfaces.unit_of_work import UnitOfWork
from app.domain.entities.transfer import Transfer
from app.domain.enums.transfer_status import TransferStatus
from app.domain.errors import InvalidTransitionError
from app.domain.outbox.outbox_event import OutboxEvent


def cancel_transfer(uow: UnitOfWork, transfer_id: int) -> Transfer:
    with uow:
        # Row lock: two concurrent cancels (or a cancel racing a payment update)
        # are serialised, so the second one sees the new status and gets a 409.
        transfer = uow.transfers.get(transfer_id, for_update=True)
        if transfer is None:
            raise NotFoundError("Transfer not found.")
        previous_status = transfer.status.value
        try:
            transfer.cancel()
        except InvalidTransitionError as exc:
            raise ConflictError(str(exc)) from exc
        uow.transfers.save(transfer)
        # Outbox events persisted atomically with the transfer update.
        uow.outbox.add(
            OutboxEvent.transfer_cancelled(transfer.id, transfer.customer_id)
        )
        uow.outbox.add(
            OutboxEvent.transfer_status_changed(
                transfer.id,
                transfer.customer_id,
                previous_status,
                transfer.status.value,
            )
        )
        uow.commit()
        return transfer
