# Database design

Files: `database/schema.sql`, `database/sample_data.sql`, `database/queries.sql`.

| Table | Purpose | Notable constraints |
|---|---|---|
| `customers` | People who send money | `email` UNIQUE |
| `recipients` | Saved recipients; each belongs to ONE customer | FK `customer_id`; `UNIQUE (customer_id, id)` (target of the composite FK) |
| `transfers` | One row per transfer | see below |

## `transfers` constraints
- `amount NUMERIC(12,2)` with `CHECK amount BETWEEN 10 AND 1000`; `fee >= 2.00`; `total = amount + fee` (no floats anywhere).
- `status` CHECK in (`PENDING`,`PAID`,`FAILED`,`CANCELLED`).
- **Composite FK** `(customer_id, recipient_id) -> recipients(customer_id, id)`: the database itself refuses a recipient owned by another customer.
- `CHECK ((status='CANCELLED') = (cancelled_at IS NOT NULL))` keeps status and timestamp consistent.
- `UNIQUE (customer_id, idempotency_key)` and `CHECK ((idempotency_key IS NULL) = (request_hash IS NULL))`.

## Indexes
`(customer_id, created_at DESC)` for history; `(status, created_at)` for the pending-older-than-1h query and status filters; `recipients(customer_id)`.

## Query decisions (`queries.sql`)
- **(a)** `status='PENDING' AND created_at < now() - interval '1 hour'`, joined to customer and recipient names.
- **(b)** Half-open month range `[date_trunc('month', now()), +1 month)`. All statuses are counted because the brief does not exclude any (assumption). Customers with no transfer this month are omitted. Sorted by total amount DESC.
- **(c)** `NOT EXISTS` (NULL-safe, unlike `NOT IN`). Sample data includes customer 4 who has never transferred, so this query returns a row.

Sample data timestamps are relative to `now()` so the queries always show data. Seeded customers/recipients are fictional.
