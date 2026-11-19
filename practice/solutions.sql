-- 1. Per-team volume, success rate, average latency and total cost.
SELECT team, COUNT(*) AS requests, ROUND(AVG(success)*100,2) AS success_pct,
       ROUND(AVG(latency_ms),2) AS avg_latency_ms, ROUND(SUM(cost),2) AS total_cost
FROM requests GROUP BY team ORDER BY team;
-- 2. Latest request per team, with deterministic tie breaking.
WITH ranked AS (
 SELECT *, ROW_NUMBER() OVER(PARTITION BY team ORDER BY created_at DESC,id DESC) AS rn
 FROM requests
) SELECT id,team,created_at FROM ranked WHERE rn=1;
-- 3. Daily spend and running spend. Aggregate before applying the window.
WITH daily AS (SELECT created_at,SUM(cost) AS spend FROM requests GROUP BY created_at)
SELECT created_at,ROUND(spend,2),ROUND(SUM(spend) OVER(ORDER BY created_at),2) AS running_spend
FROM daily;
