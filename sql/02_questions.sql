-- Each query runs on its own after 01_clean.sql (DuckDB).
-- Q1
SELECT count(*) AS delivered_orders
FROM orders;
-- Q2
SELECT rank() OVER (ORDER BY sum(gmv - refund) DESC) AS city_rank,
       city_clean AS city,
       round(sum(gmv - refund), 2) AS net_gmv
FROM orders
WHERE post
GROUP BY city_clean
ORDER BY city_rank;
-- Q3
SELECT round(100.0 * count(*) FILTER (band = 'night') / count(*), 2) AS night_share_pct
FROM orders
WHERE post;
-- Q4
SELECT band, round(avg(gmv), 2) AS avg_order_value
FROM orders
WHERE post
GROUP BY band
ORDER BY band DESC;
-- Q5
SELECT band,
       round(100 * avg((delivered_minutes <= promised_minutes)::INT), 2) AS on_time_pct
FROM orders
WHERE post
GROUP BY band
ORDER BY band DESC;
-- Q6
WITH store AS (
  SELECT count(*) * 2300.0 *
         (SELECT date_diff('day', DATE '2026-09-28', max(ts_ist)::DATE) + 1 FROM orders) AS cost
  FROM read_csv('stores.csv')
  WHERE night_enabled
)
SELECT o.band,
       round(avg(0.22 * (o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7)
             - CASE WHEN o.band = 'night' THEN any_value(s.cost) / count(*) ELSE 0 END, 2)
         AS margin_per_order
FROM orders o
JOIN read_csv('cost_rider_by_hour.csv') c ON c.hour = hour(o.ts_ist)
CROSS JOIN store s
WHERE o.post
GROUP BY o.band
ORDER BY o.band DESC;
-- Q7
WITH store AS (
  SELECT city, count(*) * 2300.0 *
         (SELECT date_diff('day', DATE '2026-09-28', max(ts_ist)::DATE) + 1 FROM orders) AS cost
  FROM read_csv('stores.csv')
  WHERE night_enabled
  GROUP BY city
)
SELECT o.city_clean AS city,
       round(avg(0.22 * (o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7)
             - any_value(s.cost) / count(*), 2) AS night_margin_per_order
FROM orders o
JOIN read_csv('cost_rider_by_hour.csv') c ON c.hour = hour(o.ts_ist)
JOIN store s ON s.city = o.city_clean
WHERE o.post AND o.band = 'night'
GROUP BY o.city_clean
ORDER BY night_margin_per_order;
-- Q8
WITH night_customers AS (
  SELECT customer_id, count(*) AS night_orders
  FROM orders
  WHERE post AND band = 'night'
  GROUP BY customer_id
)
SELECT round(100.0 * count(*) FILTER (night_orders >= 2) / count(*), 2) AS night_repeat_pct
FROM night_customers;
-- Q9
SELECT band, round(100 * sum(refund) / sum(gmv), 2) AS refund_rate_pct
FROM orders
WHERE post
GROUP BY band
ORDER BY band DESC;
-- Q10
SELECT (SELECT count(*) FROM raw) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS utc_rows
FROM raw
WHERE created_at LIKE '%Z';
-- Q12
WITH night AS (
  SELECT customer_id, count(*) AS n
  FROM orders
  WHERE post AND band = 'night'
  GROUP BY customer_id
),
per_group AS (
  SELECT a.experiment_group, avg(coalesce(night.n, 0)) AS per_user
  FROM read_csv('experiment_assignment.csv') a
  LEFT JOIN night USING (customer_id)
  GROUP BY a.experiment_group
)
SELECT round(max(per_user) FILTER (experiment_group = 'free_delivery'), 4) AS free_delivery,
       round(max(per_user) FILTER (experiment_group = 'control'), 4) AS control,
       round(100 * (max(per_user) FILTER (experiment_group = 'free_delivery')
             / max(per_user) FILTER (experiment_group = 'control') - 1), 2) AS lift_pct
FROM per_group;
