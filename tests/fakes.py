"""In-memory repositories + Unit of Work so application/API logic is tested without a database."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

from app.application.interfaces.unit_of_work import UnitOfWork
from app.domain.entities.customer import Customer
from app.domain.entities.recipient import Recipient
from app.domain.enums.transfer_status import TransferStatus
from app.domain.errors import DuplicateIdempotencyKeyError
from app.domain.repositories.customer_repository import CustomerRepository
from app.domain.repositories.recipient_repository import RecipientRepository
from app.domain.repositories.transfer_repository import (
    TransferFilter,
    TransferRepository,
)


class Store:
    def __init__(self):
        now = datetime.now(timezone.utc)
        self.customers = {
            1: Customer(1, "Customer One", "one@example.com", now),
            2: Customer(2, "Customer Two", "two@example.com", now),
            3: Customer(3, "Customer Three", "three@example.com", now),
        }
        self.recipients = {
            1: Recipient(1, 1, "Recipient One", "R-001"),
            2: Recipient(2, 2, "Recipient Two", "R-002"),
        }
        self.transfers = {}
        self.next_id = 1
        self.commits = 0
        self.healthy = True


class FakeTransferRepo(TransferRepository):
    def __init__(self, s): self.s = s

    def add(self, t):
        if t.idempotency_key and self.find_by_idempotency_key(t.customer_id, t.idempotency_key):
            raise DuplicateIdempotencyKeyError("dup")
        t.id = self.s.next_id
        self.s.next_id += 1
        self.s.transfers[t.id] = deepcopy(t)
        return t

    def get(self, transfer_id, for_update=False):
        t = self.s.transfers.get(transfer_id)
        return deepcopy(t) if t else None

    def save(self, t): self.s.transfers[t.id] = deepcopy(t)

    def find_by_idempotency_key(self, customer_id, key):
        for t in self.s.transfers.values():
            if t.customer_id == customer_id and t.idempotency_key == key:
                return deepcopy(t)

    def _sorted(self, rows):
        return sorted(rows, key=lambda t: (t.created_at, t.id), reverse=True)

    def list_for_customer(self, customer_id, status=None):
        rows = [t for t in self.s.transfers.values() if t.customer_id == customer_id and (not status or t.status == status)]
        return [deepcopy(t) for t in self._sorted(rows)]

    def list_all(self, status=None, limit=20, offset=0):
        rows = [t for t in self.s.transfers.values() if not status or t.status == status]
        return [deepcopy(t) for t in self._sorted(rows)][offset:offset + limit]

    def filtered(self, f: TransferFilter, limit=20, offset=0):
        rows = list(self.s.transfers.values())
        if f.status is not None:
            rows = [t for t in rows if t.status == f.status]
        if f.recipient_id is not None:
            rows = [t for t in rows if t.recipient_id == f.recipient_id]
        if f.created_after is not None:
            rows = [t for t in rows if t.created_at.date() >= f.created_after]
        if f.created_before is not None:
            rows = [t for t in rows if t.created_at.date() < f.created_before]
        if f.min_amount is not None:
            rows = [t for t in rows if t.amount.amount >= f.min_amount]
        if f.max_amount is not None:
            rows = [t for t in rows if t.amount.amount <= f.max_amount]
        rows = self._sorted(rows)
        return [deepcopy(t) for t in rows][offset:offset + limit]

    def count(self, status=None):
        return len([t for t in self.s.transfers.values() if not status or t.status == status])

    def count_filtered(self, f: TransferFilter) -> int:
        return len(self.filtered(f, limit=10_000, offset=0))

    def list_pending_older_than(self, age):
        cutoff = datetime.now(timezone.utc) - age
        return [deepcopy(t) for t in self.s.transfers.values() if t.status == TransferStatus.PENDING and t.created_at < cutoff]

    def summary(self):
        by = {s.value: {"count": 0, "amount": 0, "fees": 0} for s in TransferStatus}
        for t in self.s.transfers.values():
            e = by[t.status.value]
            e["count"] += 1; e["amount"] += t.amount.amount; e["fees"] += t.fee.amount
        return {"by_status": by, "total_count": sum(v["count"] for v in by.values()),
                "total_amount": sum(v["amount"] for v in by.values()), "total_fees": sum(v["fees"] for v in by.values())}


class FakeCustomerRepo(CustomerRepository):
    def __init__(self, s): self.s = s
    def get(self, i): return self.s.customers.get(i)
    def exists(self, i): return i in self.s.customers
    def get_many(self, ids): return {i: self.s.customers[i] for i in ids if i in self.s.customers}
    def list_all(self): return list(self.s.customers.values())
    def list_without_transfers(self):
        used = {t.customer_id for t in self.s.transfers.values()}
        return [c for c in self.s.customers.values() if c.id not in used]


class FakeRecipientRepo(RecipientRepository):
    def __init__(self, s): self.s = s
    def get(self, i): return self.s.recipients.get(i)
    def exists(self, i): return i in self.s.recipients
    def get_for_customer(self, i, cid):
        r = self.s.recipients.get(i)
        return r if r and r.customer_id == cid else None
    def get_many(self, ids): return {i: self.s.recipients[i] for i in ids if i in self.s.recipients}
    def list_all(self): return list(self.s.recipients.values())


class FakeUnitOfWork(UnitOfWork):
    def __init__(self, store: Store):
        self.store = store
        self.transfers = FakeTransferRepo(store)
        self.customers = FakeCustomerRepo(store)
        self.recipients = FakeRecipientRepo(store)

    def __enter__(self): return self
    def __exit__(self, *a): return None
    def commit(self): self.store.commits += 1
    def rollback(self): pass

    def ping(self):
        if not self.store.healthy:
            raise ConnectionError("db down")
