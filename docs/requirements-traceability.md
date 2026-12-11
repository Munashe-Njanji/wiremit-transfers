# Requirements traceability

Source: `Wiremit_GT_Take-Home_Practical.pdf`. Status reflects what was actually run (see `verification-report.md`).

| # | Requirement | Implementation | Test | Status |
|---|---|---|---|---|
| T1.1 | Tables customers, recipients (belong to one customer), transfers | `database/schema.sql`; `app/infrastructure/persistence/models` | `test_orm_tables_and_columns_match_schema_sql` | Verified on PostgreSQL 16 |
| T1.2 | Status only PENDING/PAID/FAILED/CANCELLED | `ck_transfer_status` | `test_database_rejects_invalid_rows` | Verified |
| T1.3 | Types, PK/FK, constraints; saved as schema.sql | `database/schema.sql` (composite FK, CHECKs, UNIQUE) | `test_database_rejects_invalid_rows` | Verified |
| T1.4 | Sample data: >=3 customers, 4 recipients, 10 transfers, mixed statuses/dates | `database/sample_data.sql` (4 / 5 / 10) | `test_sample_data_meets_brief` | Verified |
| T1.5a | PENDING older than 1h with names | `queries.sql` (a) | `test_assessment_queries` | Verified |
| T1.5b | Per-customer totals this month, highest first | `queries.sql` (b) | `test_assessment_queries`, `test_query_b_only_counts_this_month` | Verified |
| T1.5c | Customers who never sent a transfer | `queries.sql` (c) | `test_assessment_queries` | Verified |
| T2 | Fix fee function + unit tests (10/50/66.67/100/1000), used in Task 3 | `app/domain/policies/fee_policy.py` | `tests/unit/test_fee_policy.py` | Verified |
| T3.1 | `GET /health`, error if DB unreachable | `api/routes/health.py` | `test_health.py`, `test_health_503_when_database_unreachable` | Verified |
| T3.2 | `POST /transfers`: checks, fee/total, PENDING, 201, 400 | `api/routes/transfers.py`, `use_cases/create_transfer.py` | `tests/api/test_transfers.py`, `tests/application` | Verified |
| T3.3 | `GET /transfers/{id}` / 404 | `routes/transfers.py` | `test_get_transfer_and_404` | Verified |
| T3.4 | `PATCH /transfers/{id}/cancel` / 409 | `use_cases/cancel_transfer.py` | `test_cancel_then_409`, `test_concurrent_cancels_exactly_one_wins` | Verified |
| T3.5 | `GET /customers/{id}/transfers`, newest first, `?status=` | `routes/customers.py` | `test_customer_history_newest_first_and_filter` | Verified |
| T3.6 | Automated tests for >=2 endpoints incl. invalid input | `tests/api` | full suite | Verified |
| T4.1 | Dockerfile | `Dockerfile` | CI `docker` job | **Not built locally** (no Docker in my sandbox) |
| T4.2 | compose starts API + DB, loads schema + sample data | `docker-compose.yml` | CI `docker` job | **Not run locally** |
| T4.3 | Env vars, `.env.example`, no secrets | `app/config.py`, `.env.example`, `.gitignore` | - | Reviewed |
| T4.4 | CI runs tests on every push | `.github/workflows/ci.yml` | - | **Not executed** (needs GitHub) |
| T4.5 | README: start, test, next steps | `README.md` | - | Reviewed |
| T5 | Live presentation | `README.md` demo script | - | For you to perform |
| Extra | Web UI ("Play to your strengths: web") | `app/web`, `app/templates`, `app/static` | `tests/api/test_web_routes.py` | HTML verified by tests; **not viewed in a browser** |
