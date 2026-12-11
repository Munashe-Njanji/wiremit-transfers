# API contract

Interactive docs: `/docs` (Swagger) and `/openapi.json`. Paths follow the brief exactly; the same routes also exist under `/api` (hidden from Swagger) and `POST .../cancel` is accepted as an alias of `PATCH`.

Errors are always `{"detail": "<message>"}`. Money fields are JSON **strings** (e.g. `"103.00"`) so no precision is lost.

| Method | Path | Success | Errors |
|---|---|---|---|
| GET | `/health` | 200 `{"status":"ok"}` | 503 `{"status":"error",...}` if DB unreachable |
| POST | `/transfers` | 201 transfer | 400 invalid input / unknown customer / recipient not owned / amount outside 10-1000 / >2 decimals; 409 idempotency key reused with a different body |
| GET | `/transfers/{id}` | 200 transfer | 404 |
| PATCH | `/transfers/{id}/cancel` | 200 transfer | 404; 409 if not PENDING |
| GET | `/customers/{id}/transfers?status=` | 200 list, newest first | 404 unknown customer; 400 bad status |
| GET | `/fee-preview?amount=` | 200 `{amount,fee,total}` | 400 (display helper, not in the brief) |

Validation failures are returned as **400** (not FastAPI's default 422), as the brief requires.

`POST /transfers` body: `{"customerId": 1, "recipientId": 1, "amount": "100.00"}`; optional header `Idempotency-Key` (1-128 chars). A replay returns the original transfer with header `Idempotent-Replayed: true`.

Transfer: `{id, customerId, recipientId, amount, fee, total, status, createdAt, updatedAt, cancelledAt}`.

## Web pages (server-rendered, same service)
`/`, `/dashboard`, `/ui/transfers[?status=&page=]`, `/ui/transfers/new`, `/ui/transfers/{id}`, `/ui/customers/{id}`; forms POST to `/ui/transfers` and `/ui/transfers/{id}/cancel` and redirect (POST/Redirect/GET).
