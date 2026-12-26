-- ============================================================================
-- Zippto Night Owl (v1.1) — The 12 Business Questions (SQLite SQL)
-- ============================================================================
-- Prerequisite: Run sql/00_clean_orders.sql (or scripts/load_and_clean.py)
-- Each query is tagged with `-- @query: ID | Question` so scripts/run_analysis.py
-- executes them automatically and exports results/answers.csv.
-- ============================================================================

-- @query: Q1 | How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders
FROM clean_orders
WHERE status = 'DELIVERED';

-- @query: Q2 | What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
WITH base AS (
    SELECT order_id, city, gmv
    FROM clean_orders
    WHERE status = 'DELIVERED'
      AND since_launch = 1
),
ref AS (
    SELECT base_order_id, SUM(gmv) AS refund_gmv
    FROM clean_orders
    WHERE status = 'REFUNDED'
    GROUP BY base_order_id
)
SELECT
    RANK() OVER (ORDER BY SUM(b.gmv + COALESCE(r.refund_gmv, 0)) DESC) AS rnk,
    b.city,
    ROUND(SUM(b.gmv), 2) AS gross_gmv,
    ROUND(SUM(COALESCE(r.refund_gmv, 0)), 2) AS refund_gmv,
    ROUND(SUM(b.gmv + COALESCE(r.refund_gmv, 0)), 2) AS net_gmv
FROM base b
LEFT JOIN ref r ON b.order_id = r.base_order_id
GROUP BY b.city
ORDER BY net_gmv DESC;

-- @query: Q3 | What share of orders since launch are night orders (%)?
SELECT
    SUM(is_night) AS night_orders,
    SUM(1 - is_night) AS day_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 4) AS night_share_pct
FROM clean_orders
WHERE status = 'DELIVERED'
  AND since_launch = 1;

-- @query: Q4 | What is the average order value (GMV) of night and day orders since launch?
SELECT
    CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS period,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM clean_orders
WHERE status = 'DELIVERED'
  AND since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- @query: Q5 | What is the on-time % (delivered within promised minutes) for night and day since launch?
SELECT
    CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS period,
    COUNT(*) AS orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(
        100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*),
        4
    ) AS on_time_pct
FROM clean_orders
WHERE status = 'DELIVERED'
  AND since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- @query: Q6 | What is the contribution margin per order for night and day since launch?
WITH night_store_cost AS (
    SELECT
        COUNT(*) * (SELECT value FROM cost_sheet WHERE key = 'night_store_cost_per_store_per_night_inr') AS total_store_cost
    FROM stores s
    CROSS JOIN (
        SELECT DISTINCT order_date_ist AS night_date
        FROM clean_orders
        WHERE status = 'DELIVERED'
          AND since_launch = 1
    ) d
    WHERE s.night_enabled = 1
),
order_econ AS (
    SELECT
        o.is_night,
        (SELECT value FROM cost_sheet WHERE key = 'gross_margin_on_goods') * (o.gmv - o.discount) + o.delivery_fee AS net_rev,
        r.rider_cost_per_order AS rider_cost,
        (SELECT value FROM cost_sheet WHERE key = 'packaging_cost_per_order') AS pkg_cost
    FROM clean_orders o
    JOIN cost_rider_by_hour r ON o.order_hour_ist = r.hour
    WHERE o.status = 'DELIVERED'
      AND o.since_launch = 1
)
SELECT
    CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS period,
    COUNT(*) AS orders,
    ROUND(AVG(net_rev), 2) AS avg_net_rev,
    ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
    ROUND(AVG(pkg_cost), 2) AS avg_pkg_cost,
    ROUND(
        CASE WHEN is_night = 1 THEN (SELECT total_store_cost FROM night_store_cost) / COUNT(*) ELSE 0 END,
        2
    ) AS avg_night_store_cost,
    ROUND(
        (SUM(net_rev - rider_cost - pkg_cost)
         - CASE WHEN is_night = 1 THEN (SELECT total_store_cost FROM night_store_cost) ELSE 0 END)
        / COUNT(*),
        2
    ) AS cm_per_order,
    ROUND(
        SUM(net_rev - rider_cost - pkg_cost)
        - CASE WHEN is_night = 1 THEN (SELECT total_store_cost FROM night_store_cost) ELSE 0 END,
        2
    ) AS total_cm
FROM order_econ
GROUP BY is_night
ORDER BY is_night DESC;

-- @query: Q7 | Which city has the most negative contribution margin per night order?
WITH night_store_cost_city AS (
    SELECT
        s.city,
        COUNT(*) * (SELECT value FROM cost_sheet WHERE key = 'night_store_cost_per_store_per_night_inr') AS total_store_cost
    FROM stores s
    CROSS JOIN (
        SELECT DISTINCT order_date_ist AS night_date
        FROM clean_orders
        WHERE status = 'DELIVERED'
          AND since_launch = 1
    ) d
    WHERE s.night_enabled = 1
    GROUP BY s.city
),
order_econ AS (
    SELECT
        o.city,
        (SELECT value FROM cost_sheet WHERE key = 'gross_margin_on_goods') * (o.gmv - o.discount) + o.delivery_fee AS net_rev,
        r.rider_cost_per_order AS rider_cost,
        (SELECT value FROM cost_sheet WHERE key = 'packaging_cost_per_order') AS pkg_cost
    FROM clean_orders o
    JOIN cost_rider_by_hour r ON o.order_hour_ist = r.hour
    WHERE o.status = 'DELIVERED'
      AND o.since_launch = 1
      AND o.is_night = 1
)
SELECT
    e.city,
    COUNT(*) AS night_orders,
    ROUND(AVG(e.net_rev), 2) AS avg_net_rev,
    ROUND(c.total_store_cost / COUNT(*), 2) AS avg_store_cost,
    ROUND((SUM(e.net_rev - e.rider_cost - e.pkg_cost) - c.total_store_cost) / COUNT(*), 2) AS cm_per_order,
    ROUND(SUM(e.net_rev - e.rider_cost - e.pkg_cost) - c.total_store_cost, 2) AS total_cm
FROM order_econ e
JOIN night_store_cost_city c ON e.city = c.city
GROUP BY e.city
ORDER BY cm_per_order ASC;

-- @query: Q8 | What is the night repeat rate (% of night customers with 2+ night orders)?
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM clean_orders
    WHERE status = 'DELIVERED'
      AND since_launch = 1
      AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS repeat_rate_pct
FROM cust_night;

-- @query: Q9 | What is the refund rate (refunded GMV as % of GMV) for night and day since launch?
WITH base AS (
    SELECT order_id, is_night, gmv
    FROM clean_orders
    WHERE status = 'DELIVERED'
      AND since_launch = 1
),
ref AS (
    SELECT base_order_id, SUM(ABS(gmv)) AS refunded_gmv, COUNT(*) AS ref_cnt
    FROM clean_orders
    WHERE status = 'REFUNDED'
    GROUP BY base_order_id
)
SELECT
    CASE WHEN b.is_night = 1 THEN 'night' ELSE 'day' END AS period,
    COUNT(*) AS orders,
    SUM(CASE WHEN r.ref_cnt IS NOT NULL THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(b.gmv), 2) AS gross_gmv,
    ROUND(SUM(COALESCE(r.refunded_gmv, 0)), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(COALESCE(r.refunded_gmv, 0)) / SUM(b.gmv), 4) AS refund_rate_pct
FROM base b
LEFT JOIN ref r ON b.order_id = r.base_order_id
GROUP BY b.is_night
ORDER BY b.is_night DESC;

-- @query: Q10 | How many duplicate order rows did you remove?
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;

-- @query: Q11 | How many raw rows have timestamps stamped in UTC?
SELECT COUNT(*) AS utc_raw_rows
FROM raw_orders
WHERE created_at LIKE '%Z';

-- @query: Q12 | Experiment: night orders per assigned user (free delivery vs control) and % lift?
WITH night_by_user AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM clean_orders
    WHERE status = 'DELIVERED'
      AND since_launch = 1
      AND is_night = 1
    GROUP BY customer_id
),
grp AS (
    SELECT
        e.experiment_group,
        COUNT(*) AS assigned_users,
        SUM(COALESCE(n.night_orders, 0)) AS night_orders,
        1.0 * SUM(COALESCE(n.night_orders, 0)) / COUNT(*) AS night_orders_per_user
    FROM experiment_assignment e
    LEFT JOIN night_by_user n ON e.customer_id = n.customer_id
    GROUP BY e.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(night_orders_per_user, 6) AS night_orders_per_user,
    ROUND(
        100.0 * (
            (SELECT night_orders_per_user FROM grp WHERE experiment_group = 'free_delivery')
            / (SELECT night_orders_per_user FROM grp WHERE experiment_group = 'control')
            - 1.0
        ),
        2
    ) AS pct_lift_free_vs_control
FROM grp
ORDER BY experiment_group DESC;

-- @query: D1 | Diagnostic: refund timestamp trap (base order period vs refund row period)
SELECT
    b.is_night AS base_is_night,
    r.is_night AS refund_is_night,
    COUNT(*) AS refund_rows,
    ROUND(SUM(ABS(r.gmv)), 2) AS refunded_gmv
FROM clean_orders r
JOIN clean_orders b
  ON r.base_order_id = b.order_id
 AND b.status = 'DELIVERED'
WHERE r.status = 'REFUNDED'
GROUP BY b.is_night, r.is_night
ORDER BY b.is_night, r.is_night;

-- @query: D2 | Diagnostic: CM per order sensitivity deducting 22% of refunded GMV
WITH night_store_cost AS (
    SELECT COUNT(*) * (SELECT value FROM cost_sheet WHERE key = 'night_store_cost_per_store_per_night_inr') AS total_store_cost
    FROM stores s
    CROSS JOIN (
        SELECT DISTINCT order_date_ist AS night_date
        FROM clean_orders
        WHERE status = 'DELIVERED'
          AND since_launch = 1
    ) d
    WHERE s.night_enabled = 1
),
ref AS (
    SELECT base_order_id, SUM(gmv) AS refund_gmv
    FROM clean_orders
    WHERE status = 'REFUNDED'
    GROUP BY base_order_id
),
econ AS (
    SELECT
        o.is_night,
        0.22 * (o.gmv - o.discount + COALESCE(rf.refund_gmv, 0)) + o.delivery_fee AS net_rev_after_ref,
        r.rider_cost_per_order AS rider_cost,
        7.0 AS pkg_cost
    FROM clean_orders o
    JOIN cost_rider_by_hour r ON o.order_hour_ist = r.hour
    LEFT JOIN ref rf ON o.order_id = rf.base_order_id
    WHERE o.status = 'DELIVERED'
      AND o.since_launch = 1
)
SELECT
    CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS period,
    ROUND(
        (SUM(net_rev_after_ref - rider_cost - pkg_cost)
         - CASE WHEN is_night = 1 THEN (SELECT total_store_cost FROM night_store_cost) ELSE 0 END)
        / COUNT(*),
        2
    ) AS cm_per_order_after_22pct_ref
FROM econ
GROUP BY is_night
ORDER BY is_night DESC;

-- @query: D3 | Diagnostic: experiment unit economics (before fixed night store cost)
SELECT
    e.experiment_group,
    COUNT(*) AS night_orders,
    ROUND(AVG(o.delivery_fee), 2) AS avg_delivery_fee,
    ROUND(AVG(o.gmv), 2) AS avg_gmv,
    ROUND(AVG(0.22 * (o.gmv - o.discount) + o.delivery_fee), 2) AS avg_net_rev,
    ROUND(AVG(0.22 * (o.gmv - o.discount) + o.delivery_fee - 58.0 - 7.0), 2) AS avg_cm_before_store
FROM clean_orders o
JOIN experiment_assignment e ON o.customer_id = e.customer_id
WHERE o.status = 'DELIVERED'
  AND o.since_launch = 1
  AND o.is_night = 1
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;
