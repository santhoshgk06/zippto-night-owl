-- Q1
SELECT count(*) AS delivered_orders FROM orders;
-- Q2
SELECT city_clean, round(sum(gmv),2) gmv, round(sum(refund),2) refunds, round(sum(gmv-refund),2) net_gmv
FROM orders WHERE post GROUP BY 1 ORDER BY net_gmv DESC;
-- Q3
SELECT count(*) FILTER (band='night') night, count(*) total, round(100.0*night/total,3) pct FROM orders WHERE post;
-- Q4, Q5, Q9
SELECT band, count(*) n, round(avg(gmv),2) aov,
  round(100*avg((delivered_minutes<=promised_minutes)::INT),3) on_time_pct,
  round(100*sum(refund)/sum(gmv),3) refund_rate_pct
FROM orders WHERE post GROUP BY 1 ORDER BY 1;
-- Q6, Q7
CREATE OR REPLACE TABLE econ AS
SELECT o.band, o.city_clean,
  0.22*(o.gmv-o.discount)+o.delivery_fee AS net_rev, c.rider_cost_per_order AS rider, 7.0 AS pack, o.refund
FROM orders o JOIN read_csv('cost_rider_by_hour.csv') c ON c.hour=hour(o.ts_ist) WHERE o.post;
CREATE OR REPLACE TABLE store_cost AS
WITH n AS (SELECT date_diff('day', DATE '2026-09-28', max(ts_ist)::DATE)+1 AS nights FROM orders)
SELECT city AS city_clean, count(*)*any_value(nights)*2300.0 AS cost, count(*) stores, any_value(nights) nights
FROM read_csv('stores.csv'), n WHERE night_enabled GROUP BY 1;
SELECT * FROM store_cost ORDER BY 1;
SELECT band, count(*) n, avg(net_rev) net_rev, avg(rider) rider, avg(pack) pack,
  CASE WHEN band='night' THEN any_value(t.cost)/count(*) ELSE 0 END AS store,
  avg(net_rev-rider-pack) - CASE WHEN band='night' THEN any_value(t.cost)/count(*) ELSE 0 END AS cm_per_order,
  cm_per_order-avg(refund) AS cm_if_refunds_deducted
FROM econ, (SELECT sum(cost) cost FROM store_cost) t GROUP BY band ORDER BY band;
SELECT e.city_clean, count(*) n, avg(net_rev-rider-pack)-any_value(s.cost)/count(*) AS cm_night,
  cm_night-avg(refund) AS cm_if_refunds_deducted
FROM econ e JOIN store_cost s USING (city_clean) WHERE band='night' GROUP BY 1 ORDER BY cm_night;
-- Q8
SELECT count(*) night_customers, count(*) FILTER (k>=2) repeaters, round(100.0*repeaters/night_customers,3) repeat_pct
FROM (SELECT customer_id, count(*) k FROM orders WHERE post AND band='night' GROUP BY 1);
-- Q10
SELECT (SELECT count(*) FROM raw)-(SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12
WITH u AS (SELECT customer_id, count(*) k FROM orders WHERE post AND band='night' GROUP BY 1)
SELECT a.experiment_group, count(*) users, sum(coalesce(k,0)) night_orders, avg(coalesce(k,0)) per_user
FROM read_csv('experiment_assignment.csv') a LEFT JOIN u USING (customer_id) GROUP BY 1 ORDER BY 1;
