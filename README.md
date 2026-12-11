# Wiremit Transfers Service

Take-home practical for **Graduate Trainee (Engineering)**: a small USD transfers service with a PostgreSQL database, a REST API, a server-rendered web UI, Docker and CI.

> Demonstration only. No real money moves and no payment provider is connected.

## Table of contents

- [Where I focused and why](#where-i-focused-and-why)
- [Quick start (Docker)](#quick-start-docker)
- [Run locally (without Docker)](#run-locally-without-docker)
- [Run the tests](#run-the-tests)
- [The three SQL queries](#the-three-sql-queries)
- [API summary](#api-summary)
- [Demo script (Task 5)](#demo-script-task-5)
- [Project layout](#project-layout)
- [Assumptions](#assumptions)
- [Not finished / known limitations](#not-finished--known-limitations)
- [What I would do next](#what-i-would-do-next)
- [Documentation](#documentation)

## Where I focused and why
**Backend and data.** The fee logic, validation and lifecycle live in a framework-free domain layer; persistence sits behind repository and Unit-of-Work interfaces; the schema enforces the same rules again (composite FK so a recipient must belong to the customer, CHECKs, unique idempotency key). I also added a small Jinja web UI that calls the same service as the API.

## Quick start (Docker)
```bash
cp .env.example .env          # optional: defaults work without it
docker compose up --build
```
- Dashboard: http://localhost:8000/ &nbsp;|&nbsp; Overview: http://localhost:8000/home &nbsp;|&nbsp; Swagger: http://localhost:8000/docs &nbsp;|&nbsp; ReDoc: http://localhost:8000/redoc &nbsp;|&nbsp; Health: http://localhost:8000/health

The database starts first, loads `database/schema.sql` and `database/sample_data.sql` on first run, then the API starts. Reset data: `docker compose down -v`.

## Run locally (without Docker)
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
createdb wiremit_transfers                       # or use any PostgreSQL
export DATABASE_URL=postgresql+psycopg://wiremit:change-me@localhost:5432/wiremit_transfers
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f database/schema.sql -f database/sample_data.sql
uvicorn app.main:app --reload
```

## Run the tests
```bash
pytest tests/unit tests/application tests/api     # no database needed
# PostgreSQL integration tests (use a DISPOSABLE database: the public schema is wiped each test)
export TEST_DATABASE_URL=postgresql+psycopg://wiremit:change-me@localhost:5432/wiremit_test
pytest                                            # everything
```
Without `TEST_DATABASE_URL` the integration tests are skipped, not faked. Latest local full run: **107 passed** in 14.68s, including PostgreSQL integration tests. See the [Verification report](docs/verification-report.md) for environment details.

## The three SQL queries
```bash
psql "$DATABASE_URL" -f database/queries.sql      # (a) pending > 1h  (b) month totals  (c) never transferred
```

## API summary
| Method | Path | Notes |
|---|---|---|
| GET | `/health` | `{"status":"ok"}`; 503 if the DB is unreachable |
| POST | `/transfers` | body `customerId, recipientId, amount`; 201, or 400 with a message. Optional `Idempotency-Key` header |
| GET | `/transfers/{id}` | 404 if missing |
| PATCH | `/transfers/{id}/cancel` | 409 if not PENDING |
| GET | `/customers/{id}/transfers?status=` | newest first |

Rules: fee = 3% of amount, minimum USD 2.00, rounded half-up; amount 10.00 to 1,000.00; total = amount + fee. Details: [API contract](docs/api-contract.md).

```bash
curl -X POST localhost:8000/transfers -H 'content-type: application/json' \
     -d '{"customerId":1,"recipientId":1,"amount":"66.67"}'
```

## Demo script (Task 5)
1. `docker compose up --build`, open `/docs` and use **Back to Dashboard** to return to `/`.
2. Create a transfer (UI: *New transfer*, or the curl above) and show fee 2.00 for 66.67.
3. Try an invalid one (amount 5, or recipient 3 for customer 1) and show the 400 message.
4. Cancel it; cancel again to show 409.
5. Run `database/queries.sql` and show the three results.
6. Proud of: fee rules in a pure domain module + DB constraints backing them up. Would improve: auth, Alembic migrations, a real PAID/FAILED flow.

## Project layout
```
app/domain/          Money, FeePolicy, Transfer, repository interfaces (no framework imports)
app/application/     use cases, TransferService, UnitOfWork interface
app/infrastructure/  SQLAlchemy models, mappers, repositories, Unit of Work
app/api/             REST routes, schemas, error handling
app/web/ templates/ static/   Jinja pages, CSS, vanilla JS
database/            schema.sql, sample_data.sql, queries.sql
tests/               unit, application (fake UoW), api/web, integration (PostgreSQL)
docs/                architecture, DB design, API contract, traceability, assumptions, verification
```

## Assumptions
Listed in [Assumptions and limitations](docs/assumptions-and-limitations.md). The main ones: invalid input returns 400 (not 422); amounts with more than 2 decimals are rejected, not rounded; query (b) counts all statuses.

## Not finished / known limitations
- No authentication or authorisation; anyone can cancel any transfer. No CSRF protection (no cookies are used today; add it with login).
- Nothing moves a transfer to PAID or FAILED; the domain supports it but there is no payment integration.
- No migrations tool; schema is plain SQL run at database start.
- UI not yet checked on real devices.

## What I would do next
Authentication, Alembic migrations, a payment-provider integration with webhooks, audit log, rate limiting, and cursor pagination.

## Documentation
- [Architecture](docs/architecture.md)
- [API contract](docs/api-contract.md)
- [Database design](docs/database-design.md)
- [Requirements traceability](docs/requirements-traceability.md)
- [Verification report](docs/verification-report.md)
- [Assumptions and limitations](docs/assumptions-and-limitations.md)
