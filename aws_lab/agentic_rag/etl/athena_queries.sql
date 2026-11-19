-- In Athena, select your Glue database and the lab workgroup first.
-- Wait for the Glue job to succeed before running these statements one at a time.

-- Expected: 9 expenses, 204000.00 INR, 2026-09-15 through 2026-11-01.
SELECT COUNT(*) AS expense_count, SUM(amount_inr) AS total_inr,
       MIN(event_date) AS first_date, MAX(event_date) AS last_date
FROM spend;

-- The exact bounded aggregation used by the agent tool.
-- Expected: engineering, 125000.00, 3.
SELECT department, SUM(amount_inr) AS total_inr, COUNT(*) AS expense_count
FROM spend
WHERE year = '2026' AND month = '10' AND department = 'engineering'
GROUP BY department;

-- Expected: six rows; reconcile to data/expected_spend.json.
SELECT year, month, department, SUM(amount_inr) AS total_inr,
       COUNT(*) AS expense_count
FROM spend
GROUP BY year, month, department
ORDER BY year, month, department;

-- Show the immutable snapshot used by each row; all paths must share one run.
SELECT expense_id, "$path" AS object_path
FROM spend
WHERE year = '2026' AND month = '10';

-- Partition predicate and event-date predicate express different requirements.
-- Expected: engineering 100000.00 and finance 15000.00 for these sample dates.
SELECT department, SUM(amount_inr) AS total_inr
FROM spend
WHERE year = '2026' AND month = '10'
  AND event_date >= DATE '2026-10-01' AND event_date < DATE '2026-10-09'
GROUP BY department;

-- Inspect the plan; compare partition predicates with a query lacking them.
EXPLAIN
SELECT SUM(amount_inr)
FROM spend
WHERE year = '2026' AND month = '10';

-- Record the snapshot's projection properties for a rollback drill.
SHOW CREATE TABLE spend;
