# Verification report

## Latest local verification

Date: 11 Dec 2026. Environment: Windows, Python 3.11.14, FastAPI 0.167.0, SQLAlchemy 2.1.10, Pydantic 2.14.4.

| Command | Result |
|---|---|
| `uv run python -m pytest -m "not postgres"` | **85 passed, 22 deselected** in 3.12s |
| `uv run python -m pytest` | **107 passed** in 14.68s |

The first local full run had 21 PostgreSQL fixture setup errors because `_load_sql()` wrapped each SQL file in `psycopg.sql.Composed`, making Psycopg send it as a quoted literal. Fixed in `tests/intergration/conftest.py` by returning the SQL file as text and executing multi-statement scripts with `prepare=False`. The subsequent full run passed, including the PostgreSQL integration tests.

Importing `app.main` through the test setup loads `.env`, which populates `TEST_DATABASE_URL` during pytest collection. The integration fixture targets `wiremit_test` and drops/recreates its `public` schema for each database-backed test. The successful run rebuilt and exercised that schema. Keep `TEST_DATABASE_URL` pointed at a disposable test database; do not use a database containing data you need.

No files in `database/` were modified.

The server-rendered screens were previously checked in the browser: home, dashboard, and new-transfer pages returned successfully after the application database was initialized.

## Previous sandbox verification (historical)

An earlier run used a Linux sandbox, Python 3.12.3, and PostgreSQL 16.2 (embedded server via `pgserver`, unix socket). The results below are historical; the latest Windows run is reported above.

### Historical commands and results
| Command | Result |
|---|---|
| `pytest tests/unit` | 35 passed |
| `pytest tests/application` | 15 passed |
| `pytest tests/api` (API + web routes, in-memory Unit of Work) | 35 passed |
| `TEST_DATABASE_URL=... pytest tests/integration` (real PostgreSQL 16) | 22 passed |
| `TEST_DATABASE_URL=... pytest` (everything) | **107 passed** |
| `pytest` with no `TEST_DATABASE_URL` | 86 passed, 21 skipped (integration tests skip, they do not fake a pass) |
| `schema.sql` + `sample_data.sql` + `queries.sql` applied to a clean database | no errors; query output checked by hand |
| `uvicorn app.main:app` against PostgreSQL, then `curl` | `/health` ok; POST 66.67 -> fee 2.00; amount 5 -> 400; cancel 200 then 409; `/`, `/dashboard`, `/ui/*`, `/docs`, static CSS all 200; unknown transfer page 404 |

## Defects found and fixed during verification
- Real PostgreSQL rejected inserts without an idempotency key (`request_hash` was stored while the key was NULL, violating `ck_transfer_idempotency_pair`). The in-memory tests could not see this. Fixed: the hash is stored only with a key.
- A `;` inside a SQL comment broke naive statement splitting in the query test. Comment reworded; the test strips comment lines.
- OpenAPI duplicate operation-id warning for the cancel route (PATCH + POST alias). Fixed: alias hidden from the schema.

## Not verified
- **Docker image build and `docker compose up` were not run** (Docker is unavailable in this environment).
- **The GitHub Actions workflow was not executed.** Its test steps mirror the commands above.
- **Responsive and interactive behaviour remain unverified.** The home, dashboard, and new-transfer pages were viewed in a browser, but desktop/tablet/mobile responsiveness and JavaScript interactions (fee preview, recipient filtering, menu toggle) were not fully tested.
- Concurrency tests used threads against one PostgreSQL server, not multiple app processes.
