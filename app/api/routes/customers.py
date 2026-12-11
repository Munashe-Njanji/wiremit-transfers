from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_service
from app.api.schemas import ErrorResponse, TransferRead
from app.application.services.transfer_service import TransferService
from app.domain.enums.transfer_status import TransferStatus

router = APIRouter(tags=["customers"])


@router.get(
    "/customers/{customer_id}/transfers",
    response_model=list[TransferRead],
    response_model_by_alias=True,
    responses={404: {"model": ErrorResponse}},
)
def customer_transfers(
    customer_id: int,
    service: Annotated[TransferService, Depends(get_service)],
    status: Annotated[
        TransferStatus | None, Query(description="PENDING, PAID, FAILED or CANCELLED")
    ] = None,
):
    return [
        TransferRead.from_entity(t)
        for t in service.list_customer_transfers(customer_id, status)
    ]
