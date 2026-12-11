from app.application.errors import NotFoundError
from app.application.interfaces.unit_of_work import UnitOfWork
from app.domain.entities.transfer import Transfer


def get_transfer(uow: UnitOfWork, transfer_id: int) -> Transfer:
    with uow:
        transfer = uow.transfers.get(transfer_id)
        if transfer is None:
            raise NotFoundError("Transfer not found.")
        return transfer
