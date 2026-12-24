-- DuckDB. Run from the folder that holds the CSVs.
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('orders.csv', header=true,
  types={'created_at':'VARCHAR'}, sample_size=-1);
CREATE OR REPLACE TABLE std AS
SELECT *,
  regexp_replace(order_id,'-R$','') AS base_id,
  -- 'Z' rows are UTC: shift to IST (+5:30). The rest are already IST.
  CASE WHEN created_at LIKE '%Z'
       THEN CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP) + INTERVAL 330 MINUTE
       ELSE CAST(created_at AS TIMESTAMP) END AS ts_ist,
  CASE lower(trim(city))
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city_clean
FROM raw;
-- one row per order_id (refund rows carry their own '-R' id); prefer the app copy
CREATE OR REPLACE TABLE dedup AS SELECT * FROM std
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system)=1;
CREATE OR REPLACE TABLE refunds AS
SELECT base_id, -sum(gmv) AS refund FROM dedup WHERE status='REFUNDED' AND NOT is_test GROUP BY 1;
CREATE OR REPLACE TABLE orders AS
SELECT d.*, coalesce(r.refund,0) AS refund,
  CASE WHEN hour(ts_ist)<4 THEN 'night' ELSE 'day' END AS band,
  ts_ist >= TIMESTAMP '2026-09-28' AS post
FROM dedup d LEFT JOIN refunds r USING (base_id)
WHERE d.status='DELIVERED' AND NOT d.is_test;
