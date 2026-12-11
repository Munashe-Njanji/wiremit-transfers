"""Runs against a REAL PostgreSQL. Set TEST_DATABASE_URL (CI does)."""

import threading
from decimal import Decimal

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.application.errors import ConflictError, InvalidTransferError
from app.application.services.transfer_service import TransferService
from app.domain.entities.transfer import Transfer
from app.domain.enums.transfer_status import TransferStatus
from app.domain.value_objects.money import Money
from app.infrastructure.persistence.models import Base
from app.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from app.main import create_app
from tests.intergration.conftest import ROOT

pytestmark = pytest.mark.postgres


@pytest.fixture()
def svc(seeded, session_factory):
    return TransferService(lambda: SqlAlchemyUnitOfWork(session_factory))


# ---------- schema / ORM agreement ----------
def test_orm_tables_and_columns_match_schema_sql(db):
    insp = inspect(db)
    for table in Base.metadata.sorted_tables:
        db_cols = {c["name"] for c in insp.get_columns(table.name)}
        assert db_cols == {c.name for c in table.columns}, table.name


# ---------- repositories + unit of work ----------
def test_add_and_get_roundtrip_preserves_decimals(seeded, session_factory):
    uow = SqlAlchemyUnitOfWork(session_factory)
    with uow:
        t = uow.transfers.add(Transfer.create(1, 1, Money(Decimal("66.67"))))
        assert t.id is not None
        uow.commit()
    with SqlAlchemyUnitOfWork(session_factory) as uow2:
        got = uow2.transfers.get(t.id)
    assert got is not None
    assert (
        got.amount.amount == Decimal("66.67")
        and got.fee.amount == Decimal("2.00")
        and got.total.amount == Decimal("68.67")
    )


def test_uncommitted_work_is_rolled_back(seeded, session_factory):
    with SqlAlchemyUnitOfWork(session_factory) as uow:
        uow.transfers.add(Transfer.create(1, 1, Money(Decimal(100))))
        # no commit
    with SqlAlchemyUnitOfWork(session_factory) as uow:
        assert uow.transfers.count() == 10  # only the seed rows


def test_exception_inside_uow_rolls_back(seeded, session_factory):
    with pytest.raises(RuntimeError), SqlAlchemyUnitOfWork(session_factory) as uow:
        uow.transfers.add(Transfer.create(1, 1, Money(Decimal(100))))
        raise RuntimeError("boom")
    with SqlAlchemyUnitOfWork(session_factory) as uow:
        assert uow.transfers.count() == 10


def test_listing_filter_pagination_summary(svc):
    uow = SqlAlchemyUnitOfWork(svc._uow_factory()._session_factory)
    with uow:
        assert uow.transfers.count() == 10
        assert uow.transfers.count(TransferStatus.PENDING) == 3
        rows = uow.transfers.list_for_customer(1)
        assert [t.created_at for t in rows] == sorted(
            (t.created_at for t in rows), reverse=True
        )
        assert len(uow.transfers.list_all(limit=4, offset=8)) == 2
        assert [
            t.id
            for t in uow.transfers.list_pending_older_than(
                __import__("datetime").timedelta(hours=1)
            )
        ] == [6, 1] or {
            t.id
            for t in uow.transfers.list_pending_older_than(
                __import__("datetime").timedelta(hours=1)
            )
        } == {1, 6}
        s = uow.transfers.summary()
        assert s["total_count"] == 10 and s["by_status"]["CANCELLED"]["count"] == 2
        assert [c.id for c in uow.customers.list_without_transfers()] == [4]
        assert (
            uow.recipients.get_for_customer(3, 1) is None
            and uow.recipients.get_for_customer(1, 1) is not None
        )


# ---------- use cases on Postgres ----------
def test_create_cancel_flow(svc):
    t, _ = svc.create_transfer(1, 1, "100.00")
    assert t.status is TransferStatus.PENDING
    c = svc.cancel_transfer(t.id)
    assert c.status is TransferStatus.CANCELLED and c.cancelled_at is not None
    with pytest.raises(ConflictError):
        svc.cancel_transfer(t.id)


def test_recipient_ownership_enforced(svc):
    with pytest.raises(InvalidTransferError):
        svc.create_transfer(1, 3, "100.00")


def test_idempotent_replay(svc):
    a, _ = svc.create_transfer(1, 1, "100.00", "k")
    b, replayed = svc.create_transfer(1, 1, "100.00", "k")
    assert a.id == b.id and replayed
    with pytest.raises(ConflictError):
        svc.create_transfer(1, 1, "101.00", "k")


def test_concurrent_requests_with_same_key_create_one_transfer(svc):
    results, errors = [], []

    def go():
        try:
            results.append(svc.create_transfer(1, 1, "100.00", "race-key"))
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    assert len({r[0].id for r in results}) == 1
    assert sum(1 for r in results if not r[1]) == 1  # exactly one real creation


def test_concurrent_cancels_exactly_one_wins(svc):
    t, _ = svc.create_transfer(1, 1, "100.00")
    outcomes = []

    def go():
        try:
            svc.cancel_transfer(t.id)
            outcomes.append("ok")
        except ConflictError:
            outcomes.append("conflict")

    threads = [threading.Thread(target=go) for _ in range(6)]
    [x.start() for x in threads]
    [x.join() for x in threads]
    assert sorted(outcomes) == ["conflict"] * 5 + ["ok"]


# ---------- database constraints (defence in depth) ----------
@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status) VALUES (1,1,5.00,2.00,7.00,'PENDING')",  # amount range
        "INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status) VALUES (1,1,100.00,3.00,999.00,'PENDING')",  # total mismatch
        "INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status) VALUES (1,1,100.00,3.00,103.00,'DONE')",  # status
        "INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status) VALUES (1,3,100.00,3.00,103.00,'PENDING')",  # recipient of another customer
        "INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status) VALUES (1,1,100.00,1.00,101.00,'PENDING')",  # fee below minimum
        "INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status) VALUES (1,1,100.00,3.00,103.00,'CANCELLED')",  # cancelled without cancelled_at
        "INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status) VALUES (99,1,100.00,3.00,103.00,'PENDING')",  # unknown customer
    ],
)
def test_database_rejects_invalid_rows(seeded, raw, sql):
    with pytest.raises(psycopg.errors.IntegrityError):
        raw.execute(sql)


# ---------- the three assessment queries ----------
def _run_queries(raw):
    lines = (ROOT / "database" / "queries.sql").read_text().splitlines()
    text = "\n".join(l for l in lines if not l.strip().startswith("--"))
    parts = [p for p in text.split(";") if "SELECT" in p]
    assert len(parts) == 3
    return [raw.execute(p).fetchall() for p in parts]


def test_assessment_queries(seeded, raw):
    a, b, c = _run_queries(raw)
    assert {r[0] for r in a} == {1, 6}  # PENDING and older than 1h (id 9 is 30 min old)
    assert all(r[6] == "PENDING" for r in a)
    assert [r[1] for r in a] and a[0][1] in ("Tariro Moyo", "Tendai Dube")
    totals = [r[2] for r in b]
    assert totals == sorted(totals, reverse=True) and len(b) >= 1
    assert [r[1] for r in c] == ["Chipo Sibanda"]


def test_query_b_only_counts_this_month(seeded, raw):
    _, b, _ = _run_queries(raw)
    expected = raw.execute(
        "SELECT customer_id, SUM(amount) FROM transfers WHERE created_at >= date_trunc('month', now()) GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall()
    assert [(r[0], r[2]) for r in b] == [(r[0], r[1]) for r in expected]


def test_sample_data_meets_brief(seeded, raw):
    assert raw.execute("SELECT count(*) FROM customers").fetchone()[0] >= 3
    assert raw.execute("SELECT count(*) FROM recipients").fetchone()[0] >= 4
    assert raw.execute("SELECT count(*) FROM transfers").fetchone()[0] >= 10
    assert (
        raw.execute("SELECT count(DISTINCT status) FROM transfers").fetchone()[0] == 4
    )


# ---------- full HTTP stack on PostgreSQL ----------
def test_http_end_to_end(seeded, session_factory):
    app = create_app(lambda: SqlAlchemyUnitOfWork(session_factory))
    with TestClient(app) as c:
        assert c.get("/health").json() == {"status": "ok"}
        r = c.post(
            "/transfers", json={"customerId": 1, "recipientId": 1, "amount": "100.00"}
        )
        assert r.status_code == 201 and r.json()["total"] == "103.00"
        tid = r.json()["id"]
        assert c.patch(f"/transfers/{tid}/cancel").json()["status"] == "CANCELLED"
        assert c.patch(f"/transfers/{tid}/cancel").status_code == 409
        assert (
            c.get("/dashboard").status_code == 200
            and "Recent transfers" in c.get("/dashboard").text
        )
        assert c.get("/ui/transfers").status_code == 200


def test_health_503_when_database_unreachable():
    from app.infrastructure.persistence.database import (
        make_engine,
        make_session_factory,
    )

    bad = make_session_factory(
        make_engine("postgresql+psycopg://x:y@127.0.0.1:1/none?connect_timeout=2")
    )
    with TestClient(
        create_app(lambda: SqlAlchemyUnitOfWork(bad)), raise_server_exceptions=False
    ) as c:
        r = c.get("/health")
        assert r.status_code == 503 and r.json()["status"] == "error"
