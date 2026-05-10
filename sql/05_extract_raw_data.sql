-- ============================================================
-- sql/05_extract_raw_data.sql
-- ============================================================
-- ShopStream Global | The Darko Method 2026
-- Schema: ecommerce
--
-- PURPOSE:
--   This is the production extraction query.
--   It joins all five tables in the ecommerce schema into one
--   flat file for revenue forecasting and customer segmentation.
--
-- REAL SCHEMA TABLES:
--   ecommerce.orders     — order_id, customer_id, seller_id, product_id,
--                          order_date, quantity, unit_price, discount_pct,
--                          total_amount, shipping_cost, payment_method,
--                          status, delivery_date, is_returned
--   ecommerce.customers  — customer_id, first_name, last_name, email,
--                          phone, country, city, joined_date, total_orders,
--                          total_spent, segment, is_active
--   ecommerce.products   — product_id, seller_id, product_name, category,
--                          price, cost, stock_qty, rating, review_count,
--                          is_active, listed_date
--   ecommerce.sellers    — seller_id, store_name, owner_name, email,
--                          country, category, rating, total_sales,
--                          joined_date, is_verified, commission_rate
--   ecommerce.reviews    — review_id, order_id, product_id, customer_id,
--                          rating, review_title, review_text, review_date,
--                          is_verified, helpful_votes
--
-- OUTPUT: data/raw-data.csv  (38 columns, aliased for pipeline consistency)
--
-- ALIAS CONVENTIONS (prevents ambiguous column names in the joined result):
--   orders.status         -> order_status
--   customers.country     -> customer_country
--   customers.city        -> customer_city
--   products.price        -> product_price
--   products.cost         -> product_cost
--   products.rating       -> product_rating
--   sellers.country       -> seller_country
--   sellers.rating        -> seller_rating
--   reviews.rating        -> review_rating
--   reviews.is_verified   -> is_verified_review
--
-- JOIN STRATEGY:
--   orders is the anchor table — every row in the extract is one order.
--   INNER JOINs on customers, products, sellers (every order must have
--   these) and a LEFT JOIN on reviews (not every order has a review).
--
-- HOW TO TEST IN DBEAVER:
--   Run each section individually starting with Section 1 to understand
--   each table, then run Section 5 to verify the full extract shape
--   before running python run.py.
-- ============================================================


-- ============================================================
-- SECTION 1: BASICS — Explore each table individually
-- (Run these one at a time in DBeaver)
-- ============================================================

-- 1.1 Preview orders
SELECT *
FROM ecommerce.orders
LIMIT 10;

-- 1.2 Preview customers
SELECT *
FROM ecommerce.customers
LIMIT 10;

-- 1.3 Preview products
SELECT *
FROM ecommerce.products
LIMIT 10;

-- 1.4 Preview sellers
SELECT *
FROM ecommerce.sellers
LIMIT 10;

-- 1.5 Preview reviews
SELECT *
FROM ecommerce.reviews
LIMIT 10;

-- 1.6 Row counts across all five tables
SELECT 'orders'    AS table_name, COUNT(*) AS row_count FROM ecommerce.orders
UNION ALL
SELECT 'customers', COUNT(*) FROM ecommerce.customers
UNION ALL
SELECT 'products',  COUNT(*) FROM ecommerce.products
UNION ALL
SELECT 'sellers',   COUNT(*) FROM ecommerce.sellers
UNION ALL
SELECT 'reviews',   COUNT(*) FROM ecommerce.reviews;

-- 1.7 Distinct order statuses
SELECT DISTINCT status
FROM ecommerce.orders
ORDER BY status;

-- 1.8 Distinct payment methods
SELECT DISTINCT payment_method
FROM ecommerce.orders
ORDER BY payment_method;

-- 1.9 Distinct customer segments
SELECT DISTINCT segment
FROM ecommerce.customers
ORDER BY segment;

-- 1.10 Distinct product categories
SELECT DISTINCT category
FROM ecommerce.products
ORDER BY category;

-- 1.11 Distinct seller countries
SELECT DISTINCT country
FROM ecommerce.sellers
ORDER BY country;

-- 1.12 Review rating distribution (1–5 scale)
SELECT
    rating,
    COUNT(*) AS total_reviews
FROM ecommerce.reviews
GROUP BY rating
ORDER BY rating;

-- 1.13 Distinct review verification status
SELECT DISTINCT is_verified
FROM ecommerce.reviews;

-- 1.14 Return rate overview
SELECT
    COUNT(*)                                            AS total_orders,
    COUNT(CASE WHEN is_returned THEN 1 END)            AS total_returns,
    ROUND(
        COUNT(CASE WHEN is_returned THEN 1 END)::NUMERIC
        / NULLIF(COUNT(*), 0) * 100, 2
    )                                                  AS return_rate_pct
FROM ecommerce.orders;


-- ============================================================
-- SECTION 2: AGGREGATIONS — Summary statistics
-- ============================================================

-- 2.1 Overall revenue summary
SELECT
    COUNT(*)                                            AS total_orders,
    SUM(total_amount)                                  AS total_revenue,
    ROUND(AVG(total_amount)::NUMERIC, 2)               AS avg_order_value,
    SUM(shipping_cost)                                 AS total_shipping_revenue,
    COUNT(CASE WHEN is_returned THEN 1 END)            AS total_returns,
    ROUND(
        COUNT(CASE WHEN is_returned THEN 1 END)::NUMERIC
        / NULLIF(COUNT(*), 0) * 100, 2
    )                                                  AS return_rate_pct
FROM ecommerce.orders;

-- 2.2 Revenue by seller
SELECT
    s.seller_id,
    s.store_name,
    s.country                                          AS seller_country,
    s.is_verified,
    COUNT(o.order_id)                                  AS total_orders,
    SUM(o.total_amount)                                AS total_revenue,
    ROUND(AVG(o.total_amount)::NUMERIC, 2)             AS avg_order_value,
    SUM(o.shipping_cost)                               AS total_shipping,
    COUNT(CASE WHEN o.is_returned THEN 1 END)          AS total_returns,
    ROUND(
        COUNT(CASE WHEN o.is_returned THEN 1 END)::NUMERIC
        / NULLIF(COUNT(o.order_id), 0) * 100, 2
    )                                                  AS return_rate_pct
FROM ecommerce.orders o
JOIN ecommerce.sellers s ON o.seller_id = s.seller_id
GROUP BY s.seller_id, s.store_name, s.country, s.is_verified
ORDER BY total_revenue DESC;

-- 2.3 Return rates by product category
SELECT
    p.category,
    COUNT(o.order_id)                                  AS total_orders,
    SUM(o.total_amount)                                AS total_revenue,
    COUNT(CASE WHEN o.is_returned THEN 1 END)          AS total_returns,
    ROUND(
        COUNT(CASE WHEN o.is_returned THEN 1 END)::NUMERIC
        / NULLIF(COUNT(o.order_id), 0) * 100, 2
    )                                                  AS return_rate_pct
FROM ecommerce.orders o
JOIN ecommerce.products p ON o.product_id = p.product_id
GROUP BY p.category
ORDER BY return_rate_pct DESC;

-- 2.4 Average review score per seller
SELECT
    s.seller_id,
    s.store_name,
    s.country                                          AS seller_country,
    COUNT(r.review_id)                                 AS total_reviews,
    ROUND(AVG(r.rating)::NUMERIC, 2)                   AS avg_review_score,
    COUNT(CASE WHEN r.rating >= 4 THEN 1 END)          AS positive_reviews,
    COUNT(CASE WHEN r.rating <= 2 THEN 1 END)          AS negative_reviews
FROM ecommerce.sellers s
JOIN ecommerce.orders o  ON s.seller_id  = o.seller_id
JOIN ecommerce.reviews r ON o.order_id   = r.order_id
GROUP BY s.seller_id, s.store_name, s.country
ORDER BY avg_review_score DESC;

-- 2.5 Revenue by customer segment
SELECT
    c.segment,
    COUNT(DISTINCT c.customer_id)                      AS total_customers,
    COUNT(o.order_id)                                  AS total_orders,
    SUM(o.total_amount)                                AS total_revenue,
    ROUND(AVG(o.total_amount)::NUMERIC, 2)             AS avg_order_value
FROM ecommerce.customers c
JOIN ecommerce.orders o ON c.customer_id = o.customer_id
GROUP BY c.segment
ORDER BY total_revenue DESC;

-- 2.6 Revenue by payment method
SELECT
    payment_method,
    COUNT(*)                                            AS total_orders,
    SUM(total_amount)                                  AS total_revenue,
    ROUND(AVG(total_amount)::NUMERIC, 2)               AS avg_order_value
FROM ecommerce.orders
GROUP BY payment_method
ORDER BY total_revenue DESC;

-- 2.7 Monthly revenue trend
SELECT
    DATE_TRUNC('month', order_date)                    AS month,
    COUNT(*)                                            AS total_orders,
    SUM(total_amount)                                  AS total_revenue,
    COUNT(CASE WHEN is_returned THEN 1 END)            AS total_returns
FROM ecommerce.orders
GROUP BY month
ORDER BY month;

-- 2.8 Top 10 products by revenue
SELECT
    p.product_id,
    p.product_name,
    p.category,
    COUNT(o.order_id)                                  AS times_ordered,
    SUM(o.quantity)                                    AS total_units_sold,
    SUM(o.total_amount)                                AS total_revenue
FROM ecommerce.products p
JOIN ecommerce.orders o ON p.product_id = o.product_id
GROUP BY p.product_id, p.product_name, p.category
ORDER BY total_revenue DESC
LIMIT 10;


-- ============================================================
-- SECTION 3: JOINS — Combined views
-- ============================================================

-- 3.1 Orders with customer details
SELECT
    o.order_id,
    o.order_date,
    o.status,
    o.total_amount,
    o.is_returned,
    c.first_name,
    c.last_name,
    c.segment,
    c.country                                          AS customer_country,
    c.city                                             AS customer_city
FROM ecommerce.orders o
JOIN ecommerce.customers c ON o.customer_id = c.customer_id
ORDER BY o.order_date DESC
LIMIT 20;

-- 3.2 Orders with product and seller details
SELECT
    o.order_id,
    o.order_date,
    o.quantity,
    o.unit_price,
    o.discount_pct,
    o.total_amount,
    p.product_name,
    p.category,
    p.price                                            AS product_price,
    s.store_name,
    s.is_verified
FROM ecommerce.orders o
JOIN ecommerce.products p ON o.product_id = p.product_id
JOIN ecommerce.sellers s  ON o.seller_id  = s.seller_id
ORDER BY o.order_date DESC
LIMIT 20;

-- 3.3 Full five-table join — one row per order with all context
SELECT
    o.order_id,
    o.order_date,
    o.status,
    o.total_amount,
    o.is_returned,
    c.first_name,
    c.last_name,
    c.segment,
    c.country                                          AS customer_country,
    p.product_name,
    p.category,
    s.store_name,
    s.is_verified,
    r.rating                                           AS review_rating,
    r.review_date
FROM ecommerce.orders o
JOIN ecommerce.customers c ON o.customer_id = c.customer_id
JOIN ecommerce.products p  ON o.product_id  = p.product_id
JOIN ecommerce.sellers s   ON o.seller_id   = s.seller_id
LEFT JOIN ecommerce.reviews r ON o.order_id = r.order_id
ORDER BY o.order_date DESC;

-- 3.4 Returned orders with full context
SELECT
    o.order_id,
    o.order_date,
    o.total_amount,
    c.first_name || ' ' || c.last_name                 AS customer_name,
    c.segment,
    p.product_name,
    p.category,
    s.store_name,
    r.rating                                           AS review_rating,
    r.review_title
FROM ecommerce.orders o
JOIN ecommerce.customers c ON o.customer_id = c.customer_id
JOIN ecommerce.products p  ON o.product_id  = p.product_id
JOIN ecommerce.sellers s   ON o.seller_id   = s.seller_id
LEFT JOIN ecommerce.reviews r ON o.order_id = r.order_id
WHERE o.is_returned = TRUE
ORDER BY o.order_date DESC;

-- 3.5 Top customers by total spend with return behaviour
SELECT
    c.customer_id,
    c.first_name || ' ' || c.last_name                 AS customer_name,
    c.segment,
    c.country,
    COUNT(o.order_id)                                  AS total_orders,
    SUM(o.total_amount)                                AS total_spent,
    COUNT(CASE WHEN o.is_returned THEN 1 END)          AS total_returns,
    ROUND(AVG(r.rating)::NUMERIC, 2)                   AS avg_review_score
FROM ecommerce.customers c
JOIN ecommerce.orders o   ON c.customer_id = o.customer_id
LEFT JOIN ecommerce.reviews r ON o.order_id = r.order_id
GROUP BY c.customer_id, c.first_name, c.last_name, c.segment, c.country
ORDER BY total_spent DESC
LIMIT 10;


-- ============================================================
-- SECTION 4: CTEs & WINDOW FUNCTIONS
-- ============================================================

-- 4.1 CTE — Customer lifetime value summary
WITH customer_ltv AS (
    SELECT
        c.customer_id,
        c.first_name || ' ' || c.last_name             AS customer_name,
        c.segment,
        c.country,
        COUNT(o.order_id)                              AS total_orders,
        SUM(o.total_amount)                            AS total_spent,
        ROUND(AVG(o.total_amount)::NUMERIC, 2)         AS avg_order_value,
        COUNT(CASE WHEN o.is_returned THEN 1 END)      AS total_returns,
        ROUND(
            COUNT(CASE WHEN o.is_returned THEN 1 END)::NUMERIC
            / NULLIF(COUNT(o.order_id), 0) * 100, 2
        )                                              AS return_rate_pct,
        ROUND(AVG(r.rating)::NUMERIC, 2)               AS avg_review_score
    FROM ecommerce.customers c
    JOIN ecommerce.orders o   ON c.customer_id = o.customer_id
    LEFT JOIN ecommerce.reviews r ON o.order_id = r.order_id
    GROUP BY
        c.customer_id, c.first_name, c.last_name,
        c.segment, c.country
)
SELECT *
FROM customer_ltv
ORDER BY total_spent DESC;

-- 4.2 Window function — Rank customers by total spend (global)
SELECT
    c.customer_id,
    c.first_name || ' ' || c.last_name                 AS customer_name,
    c.segment,
    c.country,
    SUM(o.total_amount)                                AS total_spent,
    RANK() OVER (
        ORDER BY SUM(o.total_amount) DESC
    )                                                  AS spend_rank
FROM ecommerce.customers c
JOIN ecommerce.orders o ON c.customer_id = o.customer_id
GROUP BY
    c.customer_id, c.first_name, c.last_name,
    c.segment, c.country
ORDER BY spend_rank;

-- 4.3 Window function — Rank customers by spend within each segment
SELECT
    c.first_name || ' ' || c.last_name                 AS customer_name,
    c.segment,
    SUM(o.total_amount)                                AS total_spent,
    RANK() OVER (
        PARTITION BY c.segment
        ORDER BY SUM(o.total_amount) DESC
    )                                                  AS rank_in_segment
FROM ecommerce.customers c
JOIN ecommerce.orders o ON c.customer_id = o.customer_id
GROUP BY
    c.customer_id, c.first_name, c.last_name, c.segment
ORDER BY c.segment, rank_in_segment;

-- 4.4 Window function — Running total revenue over time
SELECT
    order_date,
    total_amount,
    SUM(total_amount) OVER (ORDER BY order_date)       AS running_total_revenue
FROM ecommerce.orders
ORDER BY order_date;

-- 4.5 Window function — Rank sellers by revenue within each product category
SELECT
    s.store_name,
    p.category,
    SUM(o.total_amount)                                AS total_revenue,
    RANK() OVER (
        PARTITION BY p.category
        ORDER BY SUM(o.total_amount) DESC
    )                                                  AS rank_in_category
FROM ecommerce.orders o
JOIN ecommerce.sellers s  ON o.seller_id  = s.seller_id
JOIN ecommerce.products p ON o.product_id = p.product_id
GROUP BY s.seller_id, s.store_name, p.category
ORDER BY p.category, rank_in_category;

-- 4.6 CTE + Window — Month-over-month revenue growth
WITH monthly_revenue AS (
    SELECT
        DATE_TRUNC('month', order_date)                AS month,
        SUM(total_amount)                              AS revenue
    FROM ecommerce.orders
    GROUP BY month
)
SELECT
    month,
    revenue,
    LAG(revenue) OVER (ORDER BY month)                 AS prev_month_revenue,
    ROUND(
        (revenue - LAG(revenue) OVER (ORDER BY month))
        / NULLIF(LAG(revenue) OVER (ORDER BY month), 0) * 100, 2
    )                                                  AS pct_growth
FROM monthly_revenue
ORDER BY month;


-- ============================================================
-- SECTION 5: RAW DATA EXTRACT (produces data/raw-data.csv)
-- ============================================================
-- Joins all five tables into one flat extract of 38 columns.
-- orders is the anchor — every row is one order.
-- reviews uses LEFT JOIN — not every order has a review.
-- All aliases prevent column name collisions in the flat output.
-- Intentional NULLs in review_* columns are preserved.
-- Module 05 ETL will handle them.
-- ============================================================

SELECT
    -- ── orders ───────────────────────────────────────────────
    o.order_id,
    o.customer_id,
    o.seller_id,
    o.product_id,
    o.order_date,
    o.quantity,
    o.unit_price,
    o.discount_pct,
    o.total_amount,
    o.shipping_cost,
    o.payment_method,
    o.status                                           AS order_status,
    o.delivery_date,
    o.is_returned,

    -- ── customers ────────────────────────────────────────────
    c.first_name,
    c.last_name,
    c.country                                          AS customer_country,
    c.city                                             AS customer_city,
    c.joined_date,
    c.total_orders,
    c.total_spent,
    c.segment,

    -- ── products ─────────────────────────────────────────────
    p.product_name,
    p.category,
    p.price                                            AS product_price,
    p.cost                                             AS product_cost,
    p.rating                                           AS product_rating,
    p.stock_qty,

    -- ── sellers ──────────────────────────────────────────────
    s.store_name,
    s.country                                          AS seller_country,
    s.rating                                           AS seller_rating,
    s.is_verified,
    s.commission_rate,

    -- ── reviews (LEFT JOIN — may be NULL) ────────────────────
    r.review_id,
    r.rating                                           AS review_rating,
    r.review_date,
    r.is_verified                                      AS is_verified_review,
    r.helpful_votes

FROM ecommerce.orders o

-- Every order must have a customer, product, and seller
JOIN ecommerce.customers c ON o.customer_id = c.customer_id
JOIN ecommerce.products p  ON o.product_id  = p.product_id
JOIN ecommerce.sellers s   ON o.seller_id   = s.seller_id

-- Not every order has a review — LEFT JOIN preserves all orders
LEFT JOIN ecommerce.reviews r ON o.order_id = r.order_id

ORDER BY o.order_date DESC;