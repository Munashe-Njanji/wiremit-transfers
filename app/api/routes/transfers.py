from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Response

from app.api.dependencies import get_service
from app.api.pagination import PageResponse, PaginationParams, pagination_params
from app.api.schemas import ErrorResponse, FeePreview, TransferCreate, TransferRead
from app.application.errors import InvalidTransferError
from app.application.services.transfer_service import TransferService
from app.domain.enums.transfer_status import TransferStatus
from app.domain.repositories.transfer_repository import TransferFilter

router = APIRouter(tags=["transfers"])
Service = Annotated[TransferService, Depends(get_service)]
ERRORS: dict[int | str, dict[str, Any]] = {
    400: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
}

_ALLOWED_SORT = {"created_at", "amount", "total", "updated_at"}


@router.get(
    "/transfers",
    response_model=PageResponse[TransferRead],
    response_model_by_alias=True,
    responses={400: {"model": ErrorResponse}},
    summary="List transfers",
    description=(
        "Returns a paginated, filterable list of transfers. "
        "Use `limit`/`offset` for pagination and optional query parameters to filter."
    ),
)
def list_transfers(
    service: Service,
    pagination: Annotated[PaginationParams, Depends(pagination_params)],
    status: Annotated[
        TransferStatus | None,
        Query(description="Filter by status: PENDING, PAID, FAILED or CANCELLED."),
    ] = None,
    recipient_id: Annotated[
        int | None,
        Query(alias="recipientId", description="Filter by recipient ID.", gt=0),
    ] = None,
    created_after: Annotated[
        date | None,
        Query(alias="createdAfter", description="Include only transfers created on or after this date (YYYY-MM-DD)."),
    ] = None,
    created_before: Annotated[
        date | None,
        Query(alias="createdBefore", description="Include only transfers created before this date (YYYY-MM-DD)."),
    ] = None,
    min_amount: Annotated[
        Decimal | None,
        Query(alias="minAmount", description="Minimum transfer amount (USD)."),
    ] = None,
    max_amount: Annotated[
        Decimal | None,
        Query(alias="maxAmount", description="Maximum transfer amount (USD)."),
    ] = None,
    sort_by: Annotated[
        str,
        Query(alias="sortBy", description=f"Sort field. Allowed: {', '.join(sorted(_ALLOWED_SORT))}."),
    ] = "created_at",
    sort_desc: Annotated[
        bool,
        Query(alias="sortDesc", description="Descending order (default true)."),
    ] = True,
):
    if sort_by not in _ALLOWED_SORT:
        raise InvalidTransferError(
            f"sortBy must be one of: {', '.join(sorted(_ALLOWED_SORT))}."
        )
    tf = TransferFilter(
        status=status,
        recipient_id=recipient_id,
        created_after=created_after,
        created_before=created_before,
        min_amount=min_amount,
        max_amount=max_amount,
        sort_by=sort_by,
        sort_desc=sort_desc,
    )
    page = service.list_transfers_filtered(tf, pagination)
    return PageResponse.build(
        [TransferRead.from_entity(v.transfer) for v in page.items],
        total=page.total,
        params=pagination,
    )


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
