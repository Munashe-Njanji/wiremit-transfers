"""Server-rendered pages. They call the same TransferService as the REST API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.api.dependencies import get_service
from app.application.errors import ConflictError, InvalidTransferError
from app.application.services.transfer_service import TransferService
from app.domain.enums.transfer_status import TransferStatus

router = APIRouter(include_in_schema=False)
Service = Annotated[TransferService, Depends(get_service)]

# Flash messages are looked up by fixed key, never taken from the URL as free text.
FLASH = {
    "created": ("success", "Transfer created and saved as PENDING."),
    "replayed": (
        "info",
        "This submission was already processed; showing the existing transfer.",
    ),
    "cancelled": ("success", "Transfer cancelled."),
    "cancel_failed": ("error", "Only PENDING transfers can be cancelled."),
}


def render(request: Request, template: str, status_code: int = 200, **ctx):
    flash = FLASH.get(request.query_params.get("flash", ""))
    ctx.setdefault("flash", flash)
    ctx["active"] = ctx.get("active", "")
    return request.app.state.templates.TemplateResponse(
        request, template, ctx, status_code=status_code
    )


def parse_status(value: str | None) -> TransferStatus | None:
    try:
        return TransferStatus(value) if value else None
    except ValueError:
        return None


@router.get("/", response_class=HTMLResponse)
def root_dashboard(request: Request, service: Service):
    return _dashboard_response(request, service)


@router.get("/home", response_class=HTMLResponse)
def home(request: Request):
    return render(request, "pages/home.html", active="home")


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, service: Service):
    return _dashboard_response(request, service)


def _dashboard_response(request: Request, service: TransferService):
    return render(
        request, "pages/dashboard.html", active="dashboard", **service.dashboard()
    )


@router.get("/ui/transfers", response_class=HTMLResponse)
def transfer_list(
    request: Request, service: Service, status: str | None = None, page: int = 1
):
    current = parse_status(status)
    result = service.list_transfers(current, page)
    return render(
        request,
        "pages/transfers/list.html",
        active="transfers",
        page=result,
        current_status=current.value if current else "",
        statuses=[s.value for s in TransferStatus],
    )


def _create_form(request: Request, service: TransferService, status_code=200, **extra):
    import uuid

    customers, recipients = service.form_options()
    return render(
        request,
        "pages/transfers/create.html",
        status_code=status_code,
        active="new",
        customers=customers,
        recipients=recipients,
        form=extra.pop("form", {}),
        idempotency_key=extra.pop("idempotency_key", None) or uuid.uuid4().hex,
        **extra,
    )


@router.get("/ui/transfers/new", response_class=HTMLResponse)
def new_transfer(request: Request, service: Service):
    return _create_form(request, service)


@router.post("/ui/transfers", response_class=HTMLResponse)
def create_transfer(
    request: Request,
    service: Service,
    customer_id: Annotated[str, Form()] = "",
    recipient_id: Annotated[str, Form()] = "",
    amount: Annotated[str, Form()] = "",
    idempotency_key: Annotated[str, Form()] = "",
):
    form = {"customer_id": customer_id, "recipient_id": recipient_id, "amount": amount}
    try:
        if not customer_id.isdigit() or not recipient_id.isdigit():
            raise InvalidTransferError("Please choose a customer and a recipient.")
        transfer, replayed = service.create_transfer(
            int(customer_id), int(recipient_id), amount.strip(), idempotency_key or None
        )
    except (InvalidTransferError, ConflictError) as exc:
        return _create_form(
            request,
            service,
            status_code=400,
            form=form,
            error=str(exc),
            idempotency_key=idempotency_key,
        )
    # Post/Redirect/Get: refreshing the result page cannot create a second transfer.
    flash = "replayed" if replayed else "created"
    return RedirectResponse(
        f"/ui/transfers/{transfer.id}?flash={flash}", status_code=303
    )


@router.get("/ui/transfers/{transfer_id}", response_class=HTMLResponse)
def transfer_detail(request: Request, transfer_id: int, service: Service):
    return render(
        request,
        "pages/transfers/detail.html",
        active="transfers",
        view=service.transfer_view(transfer_id),
    )


@router.post("/ui/transfers/{transfer_id}/cancel")
def cancel_transfer(transfer_id: int, service: Service):
    try:
        service.cancel_transfer(transfer_id)
        flash = "cancelled"
    except ConflictError:
        flash = "cancel_failed"
    return RedirectResponse(
        f"/ui/transfers/{transfer_id}?flash={flash}", status_code=303
    )


@router.get("/ui/customers/{customer_id}", response_class=HTMLResponse)
def customer_detail(
    request: Request, customer_id: int, service: Service, status: str | None = None
):
    current = parse_status(status)
    customer, views = service.customer_history(customer_id, current)
    return render(
        request,
        "pages/customers/detail.html",
        active="customers",
        customer=customer,
        views=views,
        current_status=current.value if current else "",
        statuses=[s.value for s in TransferStatus],
    )
