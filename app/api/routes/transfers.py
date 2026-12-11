from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Response

from app.api.dependencies import get_service
from app.api.schemas import ErrorResponse, FeePreview, TransferCreate, TransferRead
from app.application.services.transfer_service import TransferService

router = APIRouter(tags=["transfers"])
Service = Annotated[TransferService, Depends(get_service)]
ERRORS: dict[int | str, dict[str, Any]] = {
    400: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
}


@router.post(
    "/transfers",
    response_model=TransferRead,
    response_model_by_alias=True,
    status_code=201,
    responses=ERRORS,
)
def create_transfer(
    payload: TransferCreate,
    service: Service,
    response: Response,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    """Create a PENDING transfer. Send an `Idempotency-Key` header to make retries safe."""
    transfer, replayed = service.create_transfer(
        payload.customer_id, payload.recipient_id, payload.amount, idempotency_key
    )
    if replayed:
        response.headers["Idempotent-Replayed"] = "true"
    return TransferRead.from_entity(transfer)


@router.get(
    "/transfers/{transfer_id}",
    response_model=TransferRead,
    response_model_by_alias=True,
    responses=ERRORS,
)
def get_transfer(transfer_id: int, service: Service):
    return TransferRead.from_entity(service.get_transfer(transfer_id))


@router.post(
    "/transfers/{transfer_id}/cancel", include_in_schema=False
)  # alias for API clients
@router.patch(
    "/transfers/{transfer_id}/cancel",
    response_model=TransferRead,
    response_model_by_alias=True,
    responses=ERRORS,
)
def cancel_transfer(transfer_id: int, service: Service):
    """Cancel a PENDING transfer (PATCH per the brief; POST accepted as an alias). 409 otherwise."""
    return TransferRead.from_entity(service.cancel_transfer(transfer_id))


@router.get(
    "/fee-preview", response_model=FeePreview, responses={400: {"model": ErrorResponse}}
)
def fee_preview(amount: str, service: Service):
    """Preview only. The fee stored on a transfer is always computed server-side at creation."""
    a, f, t = service.preview_fee(amount)
    return FeePreview(amount=a.amount, fee=f.amount, total=t.amount)
