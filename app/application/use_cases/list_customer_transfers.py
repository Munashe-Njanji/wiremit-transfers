from app.application.errors import NotFoundError
from app.application.interfaces.unit_of_work import UnitOfWork
from app.domain.entities.transfer import Transfer
from app.domain.enums.transfer_status import TransferStatus


def list_customer_transfers(
    uow: UnitOfWork, customer_id: int, status: TransferStatus | None = None
) -> list[Transfer]:
    with uow:
        if not uow.customers.exists(customer_id):
            raise NotFoundError("Customer not found.")
        return uow.transfers.list_for_customer(customer_id, status)
