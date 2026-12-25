-- ============================================================================
-- Zippto Night Owl v1.1 - Complete Audit & 12 Business Metric Queries (SQLite)
-- ============================================================================
-- Method 1 (SQL) of the Dual-Verification Audit.
-- Definitions (from questions.md & cost_sheet.json):
--   * Night        : placed between 00:00:00 and 03:59:59 IST (hour_ist IN 0..3)
--   * Day          : all other hours IST
--   * Since launch : placed on or after 2026-09-28 00:00:00 IST
--   * Clean orders : DELIVERED only, deduplicated by canonical order_id,
--                    test orders removed (is_test = 0 AND customer_id != 'C_TEST_QA'),
--                    city spellings normalized, timestamps converted to IST.
--   * Refunds      : separate negative rows (status='REFUNDED') with '-R' suffix
--                    on order_id; linked to original DELIVERED order via
--                    base_order_id = REPLACE(order_id, '-R', '').
--   * Costs        : gross_margin_on_goods = 0.22, packaging = 7.0 INR/order,
--                    night_store_cost = 2300.0 INR per night-enabled store per night,
--                    rider_cost_per_order joined by hour_ist.
-- ============================================================================

-- Drop views if re-running
DROP VIEW IF EXISTS v_orders_standardized;
DROP VIEW IF EXISTS v_orders_dedup;
DROP VIEW IF EXISTS v_delivered_clean;
DROP VIEW IF EXISTS v_refunds_clean;
DROP VIEW IF EXISTS v_delivered_with_refunds;
DROP VIEW IF EXISTS v_store_night_spine;
DROP VIEW IF EXISTS v_order_economics;

-- 1. Standardize raw orders: UTC->IST conversion, city normalization, base_order_id
CREATE VIEW v_orders_standardized AS
SELECT
    o.order_id,
    REPLACE(o.order_id, '-R', '') AS base_order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city AS city_raw,
    CASE LOWER(TRIM(o.city))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr'       THEN 'Bengaluru'
        WHEN 'mumbai'    THEN 'Mumbai'
        WHEN 'bombay'    THEN 'Mumbai'
        WHEN 'bom'       THEN 'Mumbai'
        WHEN 'gurugram'  THEN 'Gurugram'
        WHEN 'gurgaon'   THEN 'Gurugram'
        WHEN 'ggn'       THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd'       THEN 'Hyderabad'
        ELSE 'UNKNOWN'
    END AS city,
    o.created_at AS created_at_raw,
    o.source_system,
    CASE
        WHEN o.created_at LIKE '%Z' OR o.source_system = 'legacy_pos' THEN 1
        ELSE 0
    END AS is_utc,
    -- Convert UTC ISO-8601 ('YYYY-MM-DDTHH:MM:SSZ') to IST (+05:30)
    -- Keep IST timestamps ('YYYY-MM-DD HH:MM:SS') unchanged
    CASE
        WHEN o.created_at LIKE '%Z' OR o.source_system = 'legacy_pos'
            THEN datetime(REPLACE(REPLACE(o.created_at, 'T', ' '), 'Z', ''), '+5 hours', '+30 minutes')
        ELSE datetime(o.created_at)
    END AS ts_ist,
    o.status,
    CAST(o.gmv AS REAL) AS gmv,
    CAST(o.discount AS REAL) AS discount,
    CAST(o.delivery_fee AS REAL) AS delivery_fee,
    o.promo_code,
    CAST(o.promised_minutes AS INTEGER) AS promised_minutes,
    CASE
        WHEN o.delivered_minutes IS NULL OR o.delivered_minutes = '' THEN NULL
        ELSE CAST(o.delivered_minutes AS REAL)
    END AS delivered_minutes,
    CASE
        WHEN LOWER(TRIM(CAST(o.is_test AS TEXT))) IN ('1', 'true', 'yes') THEN 1
        ELSE 0
    END AS is_test
FROM raw_orders o;

-- 2. Deduplicate semantically identical duplicate order_id rows
-- Deterministic tie-break: prefer 'app' source_system, then canonical raw city spelling
CREATE VIEW v_orders_dedup AS
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.order_id
            ORDER BY
                CASE WHEN s.source_system = 'app' THEN 0 ELSE 1 END,
                CASE WHEN s.city_raw = s.city THEN 0 ELSE 1 END,
                s.created_at_raw
        ) AS rn
    FROM v_orders_standardized s
)
SELECT
    order_id, base_order_id, customer_id, store_id, rider_id,
    city_raw, city, created_at_raw, source_system, is_utc, ts_ist,
    CAST(strftime('%H', ts_ist) AS INTEGER) AS hour_ist,
    date(ts_ist) AS date_ist,
    CASE WHEN CAST(strftime('%H', ts_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 1 ELSE 0 END AS is_night,
    CASE WHEN ts_ist >= '2026-09-28 00:00:00' THEN 1 ELSE 0 END AS since_launch,
    status, gmv, discount, delivery_fee, promo_code,
    promised_minutes, delivered_minutes, is_test
FROM ranked
WHERE rn = 1;

-- 3. Clean DELIVERED orders (non-test, deduplicated, IST)
CREATE VIEW v_delivered_clean AS
SELECT *
FROM v_orders_dedup
WHERE status = 'DELIVERED'
  AND is_test = 0
  AND customer_id != 'C_TEST_QA';

-- 4. Clean REFUNDED rows (non-test, deduplicated, aggregated by base_order_id)
CREATE VIEW v_refunds_clean AS
SELECT
    base_order_id,
    COUNT(*) AS refund_row_count,
    SUM(gmv) AS refund_gmv_neg,
    ABS(SUM(gmv)) AS refund_gmv_abs,
    MIN(ts_ist) AS refund_ts_ist
FROM v_orders_dedup
WHERE status = 'REFUNDED'
  AND is_test = 0
  AND customer_id != 'C_TEST_QA'
GROUP BY base_order_id;

-- 5. Delivered orders joined with linked refund amounts (attributed to ORIGINAL order ts/city)
CREATE VIEW v_delivered_with_refunds AS
SELECT
    d.*,
    COALESCE(r.refund_row_count, 0) AS refund_count,
    COALESCE(r.refund_gmv_neg, 0.0) AS refund_gmv_neg,
    COALESCE(r.refund_gmv_abs, 0.0) AS refund_gmv_abs,
    d.gmv + COALESCE(r.refund_gmv_neg, 0.0) AS net_gmv,
    CASE WHEN d.delivered_minutes <= d.promised_minutes THEN 1 ELSE 0 END AS is_on_time
FROM v_delivered_clean d
LEFT JOIN v_refunds_clean r
    ON d.order_id = r.base_order_id;

-- 6. Complete store-night spine for night-enabled stores since launch (including 0-order nights!)
CREATE VIEW v_store_night_spine AS
WITH RECURSIVE dates(night_date) AS (
    SELECT date('2026-09-28')
    UNION ALL
    SELECT date(night_date, '+1 day')
    FROM dates
    WHERE night_date < (
        SELECT MAX(date_ist) FROM v_delivered_clean WHERE since_launch = 1
    )
),
night_orders_per_store_night AS (
    SELECT
        store_id,
        date_ist AS night_date,
        COUNT(*) AS night_order_count
    FROM v_delivered_clean
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY store_id, date_ist
)
SELECT
    st.store_id,
    st.city,
    d.night_date,
    COALESCE(n.night_order_count, 0) AS night_order_count,
    2300.0 AS night_store_cost_inr,
    CASE
        WHEN COALESCE(n.night_order_count, 0) > 0
            THEN 2300.0 / n.night_order_count
        ELSE NULL
    END AS allocated_cost_per_order_inr
FROM raw_stores st
CROSS JOIN dates d
LEFT JOIN night_orders_per_store_night n
    ON st.store_id = n.store_id AND d.night_date = n.night_date
WHERE LOWER(TRIM(CAST(st.night_enabled AS TEXT))) IN ('1', 'true', 'yes');

-- 7. Order-level unit economics (since launch)
CREATE VIEW v_order_economics AS
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.city,
    o.ts_ist,
    o.date_ist,
    o.hour_ist,
    o.is_night,
    o.gmv,
    o.refund_gmv_abs,
    o.net_gmv,
    o.discount,
    o.delivery_fee,
    0.22 * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
    0.22 * (o.net_gmv - o.discount) + o.delivery_fee AS net_revenue_after_refund_margin,
    rc.rider_cost_per_order AS rider_cost,
    7.0 AS packaging_cost,
    CASE
        WHEN o.is_night = 1 THEN COALESCE(sp.allocated_cost_per_order_inr, 0.0)
        ELSE 0.0
    END AS night_store_cost_alloc,
    (0.22 * (o.gmv - o.discount) + o.delivery_fee)
        - rc.rider_cost_per_order
        - 7.0
        - CASE WHEN o.is_night = 1 THEN COALESCE(sp.allocated_cost_per_order_inr, 0.0) ELSE 0.0 END
        AS contribution_margin_inr
FROM v_delivered_with_refunds o
JOIN raw_cost_rider_by_hour rc
    ON o.hour_ist = rc.hour
LEFT JOIN v_store_night_spine sp
    ON o.is_night = 1 AND o.store_id = sp.store_id AND o.date_ist = sp.night_date
WHERE o.since_launch = 1;


-- ============================================================================
-- THE 12 BUSINESS QUESTION QUERIES
-- ============================================================================

-- Q1: Delivered orders after cleaning (all 16 weeks)
-- [Q1]
SELECT COUNT(*) AS delivered_orders_clean_16w
FROM v_delivered_clean;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
-- [Q2]
SELECT
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv_abs), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM v_delivered_with_refunds
WHERE since_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: Share of orders since launch that are night orders (%)
-- [Q3]
SELECT
    SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_share_pct
FROM v_delivered_clean
WHERE since_launch = 1;

-- Q4: Average order value (GMV) of night and day orders since launch
-- [Q4]
SELECT
    CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS segment,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(AVG(gmv), 4) AS aov_gross_gmv,
    ROUND(AVG(net_gmv), 4) AS aov_net_gmv
FROM v_delivered_with_refunds
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q5: On-time % (delivered within promised minutes: <=) for night and day since launch
-- [Q5]
SELECT
    CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS segment,
    COUNT(*) AS orders,
    SUM(is_on_time) AS on_time_orders,
    ROUND(100.0 * SUM(is_on_time) / COUNT(*), 4) AS on_time_pct_lte,
    ROUND(100.0 * SUM(CASE WHEN delivered_minutes < promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 4) AS on_time_pct_lt
FROM v_delivered_with_refunds
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q6: Contribution margin per order for night and day since launch
--     Explicitly pulls total night store cost from v_store_night_spine so
--     0-order store-nights are ALWAYS included in the numerator!
-- [Q6]
WITH spine_total AS (
    SELECT
        COUNT(*) AS total_store_nights,
        SUM(CASE WHEN night_order_count = 0 THEN 1 ELSE 0 END) AS zero_order_store_nights,
        SUM(night_store_cost_inr) AS total_night_store_cost
    FROM v_store_night_spine
)
SELECT
    CASE WHEN e.is_night = 1 THEN 'night' ELSE 'day' END AS segment,
    COUNT(*) AS orders,
    ROUND(SUM(e.net_revenue), 2) AS total_net_revenue,
    ROUND(SUM(e.rider_cost), 2) AS total_rider_cost,
    ROUND(SUM(e.packaging_cost), 2) AS total_packaging_cost,
    ROUND(CASE WHEN e.is_night = 1 THEN (SELECT total_night_store_cost FROM spine_total) ELSE 0.0 END, 2) AS total_night_store_cost,
    ROUND(
        (SUM(e.net_revenue)
         - SUM(e.rider_cost)
         - SUM(e.packaging_cost)
         - CASE WHEN e.is_night = 1 THEN (SELECT total_night_store_cost FROM spine_total) ELSE 0.0 END
        ), 2
    ) AS total_cm_inr,
    ROUND(
        (SUM(e.net_revenue)
         - SUM(e.rider_cost)
         - SUM(e.packaging_cost)
         - CASE WHEN e.is_night = 1 THEN (SELECT total_night_store_cost FROM spine_total) ELSE 0.0 END
        ) / COUNT(*), 4
    ) AS cm_per_order_inr
FROM v_order_economics e
GROUP BY e.is_night
ORDER BY e.is_night DESC;

-- Q7: City with most negative contribution margin per night order
--     (Uses city-level v_store_night_spine so 0-order store-nights stay attributed to their city!)
-- [Q7]
WITH city_store_cost AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        SUM(CASE WHEN night_order_count = 0 THEN 1 ELSE 0 END) AS zero_order_store_nights,
        SUM(night_store_cost_inr) AS city_night_store_cost
    FROM v_store_night_spine
    GROUP BY city
),
city_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(refund_gmv_abs) AS refunded_gmv
    FROM v_order_economics
    WHERE is_night = 1
    GROUP BY city
)
SELECT
    c.city,
    o.night_orders,
    c.store_nights,
    c.zero_order_store_nights,
    ROUND(o.net_revenue, 2) AS net_revenue,
    ROUND(o.rider_cost, 2) AS rider_cost,
    ROUND(o.packaging_cost, 2) AS packaging_cost,
    ROUND(c.city_night_store_cost, 2) AS night_store_cost,
    ROUND(o.net_revenue - o.rider_cost - o.packaging_cost - c.city_night_store_cost, 2) AS total_night_cm,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost - c.city_night_store_cost) / o.night_orders, 4) AS cm_per_night_order,
    ROUND((o.net_revenue - 0.22 * o.refunded_gmv - o.rider_cost - o.packaging_cost - c.city_night_store_cost) / o.night_orders, 4) AS cm_per_night_order_ref_margin_adj,
    ROUND((o.net_revenue - o.refunded_gmv - o.rider_cost - o.packaging_cost - c.city_night_store_cost) / o.night_orders, 4) AS cm_per_night_order_ref_full_adj
FROM city_store_cost c
JOIN city_orders o ON c.city = o.city
ORDER BY cm_per_night_order ASC;

-- Q8: Night repeat rate (% of customers with >=1 night order who placed >=2)
-- [Q8]
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM v_delivered_clean
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers_1plus,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS night_customers_2plus,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day since launch
-- [Q9]
SELECT
    CASE WHEN is_night = 1 THEN 'night' ELSE 'day' END AS segment,
    COUNT(*) AS orders,
    SUM(CASE WHEN refund_count > 0 THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv_abs), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_gmv_abs) / SUM(gmv), 4) AS refund_rate_pct
FROM v_delivered_with_refunds
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q10: Duplicate order rows removed (total raw vs dedup by canonical order_id, plus breakdown)
-- [Q10]
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed_total
FROM v_orders_standardized;

-- Q11: Raw rows with timestamps stamped in UTC
-- [Q11]
SELECT
    COUNT(*) AS raw_rows_total,
    SUM(CASE WHEN created_at_raw LIKE '%Z' THEN 1 ELSE 0 END) AS raw_rows_utc_by_Z,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS raw_rows_utc_by_source,
    SUM(CASE WHEN is_utc = 1 THEN 1 ELSE 0 END) AS raw_rows_utc_combined
FROM v_orders_standardized;

-- Q12: Experiment - night orders per assigned user (free_delivery vs control) and % lift
--      Denominator = ALL assigned users in experiment_assignment (including 0-order users!)
-- [Q12]
WITH user_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders,
        SUM(gmv) AS night_gmv,
        SUM(delivery_fee) AS night_delivery_fee
    FROM v_delivered_clean
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
),
assigned AS (
    SELECT
        ea.customer_id,
        ea.experiment_group,
        COALESCE(un.night_orders, 0) AS night_orders,
        COALESCE(un.night_gmv, 0.0) AS night_gmv,
        COALESCE(un.night_delivery_fee, 0.0) AS night_delivery_fee
    FROM raw_experiment_assignment ea
    LEFT JOIN user_night un ON ea.customer_id = un.customer_id
)
SELECT
    experiment_group,
    COUNT(*) AS assigned_users,
    SUM(CASE WHEN night_orders > 0 THEN 1 ELSE 0 END) AS ordering_users,
    SUM(night_orders) AS total_night_orders,
    ROUND(1.0 * SUM(night_orders) / COUNT(*), 6) AS night_orders_per_assigned_user,
    ROUND(100.0 * SUM(CASE WHEN night_orders > 0 THEN 1 ELSE 0 END) / COUNT(*), 4) AS conversion_pct,
    ROUND(1.0 * SUM(night_orders) / SUM(CASE WHEN night_orders > 0 THEN 1 ELSE 0 END), 4) AS orders_per_ordering_user
FROM assigned
GROUP BY experiment_group
ORDER BY experiment_group;
