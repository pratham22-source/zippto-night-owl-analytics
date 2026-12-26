-- ============================================================================
-- Zippto Night Owl (v1.1) — Step 0: Cleaned Orders Table (SQLite SQL)
-- ============================================================================
-- Transformations:
--   1. Normalize 13 raw city spellings into 4 canonical cities.
--   2. Convert UTC ISO-Z timestamps (source_system = 'legacy_pos') to IST (+05:30).
--   3. Deduplicate strictly by order_id (preferring canonical 'app' record).
--   4. Exclude test orders (is_test = 'True', customer_id = 'C_TEST_QA').
--   5. Derive base_order_id (strips '-R' suffix on refunds), IST date/hour,
--      is_night (00:00-03:59 IST), and since_launch (>= 2026-09-28 00:00 IST).
-- ============================================================================

DROP TABLE IF EXISTS clean_orders;

CREATE TABLE clean_orders AS
WITH normalized AS (
    SELECT
        order_id,
        REPLACE(order_id, '-R', '') AS base_order_id,
        customer_id,
        store_id,
        rider_id,
        CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr'       THEN 'Bengaluru'
            WHEN 'mumbai'    THEN 'Mumbai'
            WHEN 'bombay'    THEN 'Mumbai'
            WHEN 'mum'       THEN 'Mumbai'
            WHEN 'gurugram'  THEN 'Gurugram'
            WHEN 'gurgaon'   THEN 'Gurugram'
            WHEN 'ggn'       THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd'       THEN 'Hyderabad'
            ELSE TRIM(city)
        END AS city,
        CASE
            WHEN created_at LIKE '%Z' THEN
                datetime(REPLACE(REPLACE(created_at, 'T', ' '), 'Z', ''), '+5 hours', '+30 minutes')
            ELSE created_at
        END AS created_at_ist,
        source_system,
        status,
        gmv,
        discount,
        delivery_fee,
        promo_code,
        promised_minutes,
        delivered_minutes,
        is_test,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, created_at
        ) AS rn
    FROM raw_orders
)
SELECT
    order_id,
    base_order_id,
    customer_id,
    store_id,
    rider_id,
    city,
    created_at_ist,
    DATE(created_at_ist) AS order_date_ist,
    CAST(STRFTIME('%H', created_at_ist) AS INTEGER) AS order_hour_ist,
    CASE WHEN CAST(STRFTIME('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 1 ELSE 0 END AS is_night,
    CASE WHEN created_at_ist >= '2026-09-28 00:00:00' THEN 1 ELSE 0 END AS since_launch,
    source_system,
    status,
    gmv,
    discount,
    delivery_fee,
    promo_code,
    promised_minutes,
    delivered_minutes,
    is_test
FROM normalized
WHERE rn = 1
  AND is_test = 'False';

CREATE INDEX IF NOT EXISTS idx_clean_status     ON clean_orders(status);
CREATE INDEX IF NOT EXISTS idx_clean_base_oid   ON clean_orders(base_order_id);
CREATE INDEX IF NOT EXISTS idx_clean_cust       ON clean_orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_clean_store_date ON clean_orders(store_id, order_date_ist);
