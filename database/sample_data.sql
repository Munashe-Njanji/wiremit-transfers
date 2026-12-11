-- Demonstration data only (fictional people). Timestamps are relative to "now"
-- so the three assessment queries always have something to show.
-- Run after schema.sql: psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f database/sample_data.sql -U wiremit

INSERT INTO customers (id, name, email) VALUES
  (1, 'Tariro Moyo',    'tariro@example.com'),
  (2, 'Tendai Dube',    'tendai@example.com'),
  (3, 'Rudo Ncube',     'rudo@example.com'),
  (4, 'Chipo Sibanda',  'chipo@example.com')   -- has never sent a transfer (query c)
ON CONFLICT (id) DO NOTHING;


INSERT INTO recipients (id, customer_id, name, account_reference) VALUES
  (1, 1, 'Nyasha Moyo',    'ACC-1001'),
  (2, 1, 'Kundai Moyo',    'ACC-1002'),
  (3, 2, 'Farai Dube',     'ACC-2001'),
  (4, 3, 'Rutendo Ncube',  'ACC-3001'),
  (5, 4, 'Tafara Sibanda', 'ACC-4001')
ON CONFLICT (id) DO NOTHING;


-- cur(x): a time x ago but never before the start of this month (so it is always "this month").
-- prev(x): last month.
INSERT INTO transfers (id, customer_id, recipient_id, amount, fee, total, status, created_at, updated_at, cancelled_at) VALUES
  (1,  1, 1,  100.00,  3.00,  103.00, 'PENDING',   GREATEST(date_trunc('month', now()), now() - INTERVAL '3 hours'),    GREATEST(date_trunc('month', now()), now() - INTERVAL '3 hours'), NULL),
  (2,  1, 2,   50.00,  2.00,   52.00, 'PAID',      GREATEST(date_trunc('month', now()), now() - INTERVAL '2 days'),     GREATEST(date_trunc('month', now()), now() - INTERVAL '2 days'), NULL),
  (3,  1, 1,  250.00,  7.50,  257.50, 'FAILED',    GREATEST(date_trunc('month', now()), now() - INTERVAL '8 days'),     GREATEST(date_trunc('month', now()), now() - INTERVAL '8 days'), NULL),
  (4,  1, 2,   10.00,  2.00,   12.00, 'CANCELLED', date_trunc('month', now()) - INTERVAL '3 days',                      date_trunc('month', now()) - INTERVAL '3 days',  date_trunc('month', now()) - INTERVAL '3 days'),
  (5,  2, 3,  500.00, 15.00,  515.00, 'PAID',      GREATEST(date_trunc('month', now()), now() - INTERVAL '1 day'),      GREATEST(date_trunc('month', now()), now() - INTERVAL '1 day'),  NULL),
  (6,  2, 3,   66.67,  2.00,   68.67, 'PENDING',   GREATEST(date_trunc('month', now()), now() - INTERVAL '90 minutes'), GREATEST(date_trunc('month', now()), now() - INTERVAL '90 minutes'), NULL),
  (7,  2, 3, 1000.00, 30.00, 1030.00, 'FAILED',    date_trunc('month', now()) - INTERVAL '10 days',                     date_trunc('month', now()) - INTERVAL '10 days', NULL),
  (8,  3, 4,   75.00,  2.25,   77.25, 'PAID',      GREATEST(date_trunc('month', now()), now() - INTERVAL '5 days'),     GREATEST(date_trunc('month', now()), now() - INTERVAL '5 days'), NULL),
  (9,  3, 4,   20.00,  2.00,   22.00, 'PENDING',   now() - INTERVAL '30 minutes',                                       now() - INTERVAL '30 minutes', NULL),
  (10, 3, 4,  300.00,  9.00,  309.00, 'CANCELLED', date_trunc('month', now()) - INTERVAL '5 days',                      date_trunc('month', now()) - INTERVAL '5 days',  date_trunc('month', now()) - INTERVAL '5 days')
ON CONFLICT (id) DO NOTHING;

-- Keep identity sequences ahead of the explicit sample ids.
SELECT setval(pg_get_serial_sequence('customers',  'id'), (SELECT MAX(id) FROM customers));
SELECT setval(pg_get_serial_sequence('recipients', 'id'), (SELECT MAX(id) FROM recipients));
SELECT setval(pg_get_serial_sequence('transfers',  'id'), (SELECT MAX(id) FROM transfers));
