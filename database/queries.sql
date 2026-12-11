-- Task 1 queries. Run after schema.sql and sample_data.sql.

-- (a) PENDING transfers older than 1 hour, with customer and recipient names.
--     The join also matches r.customer_id = t.customer_id (always true given the
--     composite FK) but it makes the intent explicit and lets Postgres use the index).
SELECT
    t.id            AS transfer_id,
    c.name          AS customer_name,
    r.name          AS recipient_name,
    t.amount,
    t.fee,
    t.total,
    t.status,
    t.created_at
FROM transfers  AS t
JOIN customers  AS c ON c.id = t.customer_id
JOIN recipients AS r ON r.id = t.recipient_id AND r.customer_id = t.customer_id
WHERE t.status = 'PENDING'
  AND t.created_at < CURRENT_TIMESTAMP - INTERVAL '1 hour'
ORDER BY t.created_at;

-- (b) Total amount and total fees per customer for THIS calendar month, highest first.
--     Half-open range [start of month, start of next month) avoids end-of-month edge cases.
--     All statuses are counted because the brief does not exclude any (see docs/assumptions-and-limitations.md).
--     Customers with no transfers this month are intentionally omitted (inner join).
SELECT
    c.id                       AS customer_id,
    c.name                     AS customer_name,
    SUM(t.amount)::NUMERIC(12,2) AS total_amount,
    SUM(t.fee)::NUMERIC(12,2)    AS total_fees
FROM customers AS c
JOIN transfers AS t ON t.customer_id = c.id
WHERE t.created_at >= date_trunc('month', CURRENT_TIMESTAMP)
  AND t.created_at <  date_trunc('month', CURRENT_TIMESTAMP) + INTERVAL '1 month'
GROUP BY c.id, c.name
ORDER BY total_amount DESC, c.id;

-- (c) Customers who have never sent a transfer.
--     NOT EXISTS is NULL-safe (unlike NOT IN) and uses ix_transfers_customer_created.
SELECT c.id, c.name, c.email
FROM customers AS c
WHERE NOT EXISTS (SELECT 1 FROM transfers AS t WHERE t.customer_id = c.id)
ORDER BY c.id;
