# Assumptions and limitations

## Assumptions
- The PDF is authoritative: endpoint paths have no `/api` prefix; cancel is `PATCH`; invalid input is **400**. The `/api` prefix and `POST` cancel exist only as aliases.
- Amount is rejected (not rounded) if it has more than 2 decimals. Range is inclusive: 10.00 to 1000.00.
- Fee = 3% of amount rounded half-up to cents, minimum USD 2.00. Total = amount + fee.
- Unknown customer on `POST /transfers` is **400** ("checks the customer exists"); unknown customer on the history endpoint is **404**.
- Query (b) counts every status, including FAILED and CANCELLED. Change its `WHERE` if only PAID should count.
- Statuses are exactly the four in the brief. Added columns: `updated_at`, `cancelled_at`, `idempotency_key`, `request_hash`.

## Implemented
Schema, sample data, three queries, fee policy with tests, all five endpoints, idempotency, Dockerfile, compose, CI, a Jinja web UI.

## Simulated / NOT implemented
- **No money moves** and no payment provider exists. Nothing ever sets PAID or FAILED (the domain supports `mark_paid` / `mark_failed`, but no endpoint or worker calls them).
- **No authentication or authorisation.** Anyone who can reach the service can create or cancel any transfer. The web forms use no cookies, so CSRF does not apply today; **if login is added, CSRF protection must be added with it.**
- No rate limiting, audit log, multi-currency, migration tool (Alembic) or metrics.
- The UI wordmark is plain text in a Wiremit-inspired palette; no official logo or assets are used.

## For a production payment system I would add
Auth + per-customer authorisation, Alembic migrations, a payment-provider integration with webhooks and reconciliation, an immutable ledger, audit trail, rate limits, structured logging/metrics, secrets management and PII handling.
