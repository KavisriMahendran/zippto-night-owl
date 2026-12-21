-- Q1: Delivered orders after cleaning (16 weeks)
SELECT COUNT(*) AS delivered_orders FROM orders;
-- Q2: Net GMV (GMV - refunds) by city since launch, ranked
SELECT RANK() OVER (ORDER BY SUM(gmv-refund_amount) DESC) AS rank, city,
       ROUND(SUM(gmv-refund_amount),2) AS net_gmv
FROM since_launch_orders GROUP BY city ORDER BY rank;
-- Q3: Night share of orders since launch (%)
SELECT ROUND(100.0*AVG(is_night),2) AS night_share_pct FROM since_launch_orders;
-- Q4: Average order value (GMV), night vs day, since launch
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period, ROUND(AVG(gmv),2) AS aov
FROM since_launch_orders GROUP BY is_night ORDER BY is_night DESC;
-- Q5: On-time %, night vs day, since launch
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       ROUND(100.0*AVG(delivered_minutes <= promised_minutes),2) AS on_time_pct
FROM since_launch_orders WHERE delivered_minutes IS NOT NULL GROUP BY is_night ORDER BY is_night DESC;
-- Q6: Contribution margin per order, night (incl. all store-nights) vs day
SELECT 'night' AS period, ROUND((SUM(variable_cm) - (SELECT SUM(store_cost) FROM store_night_costs))/COUNT(*),2) AS cm_per_order
FROM since_launch_orders WHERE is_night=1
UNION ALL SELECT 'day', ROUND(AVG(variable_cm),2) FROM since_launch_orders WHERE is_night=0;
-- Q7: City contribution per night order (most negative first)
WITH o AS (SELECT city, SUM(variable_cm) v, COUNT(*) n FROM since_launch_orders WHERE is_night=1 GROUP BY city),
     s AS (SELECT city, SUM(store_cost) c FROM store_night_costs GROUP BY city)
SELECT o.city, ROUND((v-c)/n,2) AS cm_per_night_order FROM o JOIN s USING(city) ORDER BY 2;
-- Q8: Night repeat rate (%)
SELECT ROUND(100.0*AVG(n>=2),2) AS night_repeat_pct, COUNT(*) AS night_customers, SUM(n>=2) AS repeaters
FROM (SELECT customer_id, COUNT(*) n FROM since_launch_orders WHERE is_night=1 GROUP BY customer_id);
-- Q9: Refunded GMV as % of GMV (refunds attributed to the original order)
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       ROUND(100.0*SUM(refund_amount)/SUM(gmv),3) AS refund_rate_pct
FROM since_launch_orders GROUP BY is_night ORDER BY is_night DESC;
-- Q10: Duplicate order rows removed
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed FROM raw_orders;
-- Q11: Raw rows stamped in UTC
SELECT COUNT(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
-- Q12: Night orders per assigned user since launch and lift
WITH a AS (SELECT experiment_group g, COUNT(*) users FROM experiment_assignment GROUP BY 1),
     n AS (SELECT experiment_group g, COUNT(*) orders FROM since_launch_orders WHERE is_night=1 GROUP BY 1),
     x AS (SELECT g, users, orders, 1.0*orders/users AS per_user FROM a JOIN n USING(g))
SELECT ROUND(f.per_user,4) AS free_delivery, ROUND(c.per_user,4) AS control,
       ROUND(100.0*(f.per_user/c.per_user-1),2) AS lift_pct
FROM x f, x c WHERE f.g='free_delivery' AND c.g='control';
