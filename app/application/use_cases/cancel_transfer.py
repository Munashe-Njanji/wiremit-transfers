from app.application.errors import ConflictError, NotFoundError
from app.application.interfaces.unit_of_work import UnitOfWork
from app.domain.entities.transfer import Transfer
from app.domain.errors import InvalidTransitionError
from app.observability.metrics import record_transfer_cancelled
from app.observability.tracing import get_tracer


def cancel_transfer(uow: UnitOfWork, transfer_id: int) -> Transfer:
    tracer = get_tracer()
    with tracer.start_as_current_span("transfer.cancel") as span:
        span.set_attribute("transfer.id", transfer_id)
        with uow:
            # Row lock: two concurrent cancels (or a cancel racing a payment update)
            # are serialised, so the second one sees the new status and gets a 409.
            transfer = uow.transfers.get(transfer_id, for_update=True)
            if transfer is None:
                raise NotFoundError("Transfer not found.")
            try:
                transfer.cancel()
            except InvalidTransitionError as exc:
                raise ConflictError(str(exc)) from exc
            uow.transfers.save(transfer)
            uow.commit()
            span.set_attribute("transfer.status", transfer.status.value)
            record_transfer_cancelled()
            return transfer
