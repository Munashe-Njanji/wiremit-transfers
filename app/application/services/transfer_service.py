"""Single entry point used by BOTH the REST API and the Jinja web routes,
so business rules live in exactly one place."""

from collections.abc import Callable
from dataclasses import dataclass

from app.api.pagination import PaginationParams
from app.application.errors import InvalidTransferError, NotFoundError
from app.application.interfaces.unit_of_work import UnitOfWork
from app.application.use_cases.cancel_transfer import cancel_transfer
from app.application.use_cases.create_transfer import create_transfer
from app.application.use_cases.get_transfer import get_transfer
from app.application.use_cases.list_customer_transfers import list_customer_transfers
from app.domain.entities.customer import Customer
from app.domain.entities.recipient import Recipient
from app.domain.entities.transfer import Transfer
from app.domain.enums.transfer_status import TransferStatus
from app.domain.errors import DomainError
from app.domain.policies.fee_policy import DEFAULT_POLICY, FeePolicy
from app.domain.repositories.transfer_repository import TransferFilter
from app.domain.value_objects.money import Money


@dataclass
class TransferView:
    transfer: Transfer
    customer_name: str
    recipient_name: str


@dataclass
class Page:
    items: list[TransferView]
    page: int
    page_size: int
    total: int

    @property
    def pages(self) -> int:
        return max(1, -(-self.total // self.page_size))


class TransferService:
    def __init__(
        self, uow_factory: Callable[[], UnitOfWork], policy: FeePolicy = DEFAULT_POLICY
    ) -> None:
        self._uow_factory = uow_factory
        self._policy = policy

    # ---- commands / lookups used by the API ----
    def create_transfer(
        self, customer_id, recipient_id, amount, idempotency_key=None
    ) -> tuple[Transfer, bool]:
        return create_transfer(
            self._uow_factory(),
            self._policy,
            customer_id,
            recipient_id,
            amount,
            idempotency_key,
        )

    def get_transfer(self, transfer_id: int) -> Transfer:
        return get_transfer(self._uow_factory(), transfer_id)

    def cancel_transfer(self, transfer_id: int) -> Transfer:
        return cancel_transfer(self._uow_factory(), transfer_id)

    def list_customer_transfers(
        self, customer_id: int, status: TransferStatus | None = None
    ) -> list[Transfer]:
        return list_customer_transfers(self._uow_factory(), customer_id, status)

    def preview_fee(self, raw_amount: object) -> tuple[Money, Money, Money]:
        try:
            amount = Money.from_input(raw_amount)
            fee = self._policy.fee_for(amount)
        except DomainError as exc:
            raise InvalidTransferError(str(exc)) from exc
        return amount, fee, amount + fee

    def ping(self) -> None:
        with self._uow_factory() as uow:
            uow.ping()

    # ---- read models used by the web UI ----
    def _views(self, uow: UnitOfWork, transfers: list[Transfer]) -> list[TransferView]:
        customers = uow.customers.get_many(list({t.customer_id for t in transfers}))
        recipients = uow.recipients.get_many(list({t.recipient_id for t in transfers}))
        return [
            TransferView(
                t, customers[t.customer_id].name, recipients[t.recipient_id].name
            )
            for t in transfers
        ]

    def transfer_view(self, transfer_id: int) -> TransferView:
        with self._uow_factory() as uow:
            transfer = uow.transfers.get(transfer_id)
            if transfer is None:
                raise NotFoundError("Transfer not found.")
            return self._views(uow, [transfer])[0]

    def list_transfers(
        self, status: TransferStatus | None, page: int, page_size: int = 10
    ) -> Page:
        page = max(1, page)
        with self._uow_factory() as uow:
            total = uow.transfers.count(status)
            rows = uow.transfers.list_all(
                status, limit=page_size, offset=(page - 1) * page_size
            )
            return Page(self._views(uow, rows), page, page_size, total)

    def list_transfers_filtered(
        self, tf: TransferFilter, pagination: PaginationParams
    ) -> Page:
        """API endpoint: rich filtering with offset/limit pagination."""
        with self._uow_factory() as uow:
            total = uow.transfers.count_filtered(tf)
            rows = uow.transfers.filtered(tf, limit=pagination.limit, offset=pagination.offset)
            # Page number is not meaningful here — use 1 as a placeholder.
            return Page(self._views(uow, rows), page=1, page_size=pagination.limit, total=total)

    def customer_history(self, customer_id: int, status: TransferStatus | None = None):
        with self._uow_factory() as uow:
            customer = uow.customers.get(customer_id)
            if customer is None:
                raise NotFoundError("Customer not found.")
            rows = uow.transfers.list_for_customer(customer_id, status)
            return customer, self._views(uow, rows)

    def form_options(self) -> tuple[list[Customer], list[Recipient]]:
        with self._uow_factory() as uow:
            return uow.customers.list_all(), uow.recipients.list_all()

    def dashboard(self) -> dict:
        with self._uow_factory() as uow:
            summary = uow.transfers.summary()
            recent = self._views(uow, uow.transfers.list_all(limit=5))
            return {"summary": summary, "recent": recent}

    def customers_without_transfers(self) -> list[Customer]:
        with self._uow_factory() as uow:
            return uow.customers.list_without_transfers()
