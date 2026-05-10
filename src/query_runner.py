# ================================================================
# src/query_runner.py
# ================================================================
# ShopStream Global
# The Darko Method 2026
#
# CONTEXT:
#   We wrote SQL in .sql files targeting the ecommerce schema.
#   Now we need to EXECUTE those queries from Python and get back
#   pandas DataFrames we can work with in the rest of the pipeline.
#
# THE ANALOGY:
#   Think of SQLQueryRunner as a store manager reviewing reports.
#   You hand it a request (a SQL query string).
#   It sends that request to the PostgreSQL database.
#   PostgreSQL retrieves the records from the storefront.
#   SQLQueryRunner packages those records as a DataFrame.
#
# KEY pandas FUNCTION: pd.read_sql()
#   pd.read_sql(sql_string, engine) executes SQL and returns a DataFrame.
#   This is what powers every Python + database workflow.
#
# WHY A CLASS AND NOT JUST pd.read_sql() DIRECTLY?
#   The class adds:
#     - Error handling  (what if the query fails?)
#     - Logging         (track what ran and when)
#     - Timing          (how long did each query take in milliseconds?)
#     - Audit history   (self.history — every run recorded as a dict)
#     - File loading    (run SQL straight from .sql files via run_file)
#   These extras make it production-grade rather than just a script.
#
# REAL SCHEMA COLUMNS USED IN THIS FILE:
#   orders    : order_id, customer_id, seller_id, product_id, order_date,
#               quantity, unit_price, discount_pct, total_amount,
#               shipping_cost, payment_method, status, delivery_date,
#               is_returned
#   customers : customer_id, first_name, last_name, email, phone,
#               country, city, joined_date, total_orders, total_spent,
#               segment, is_active
#   products  : product_id, seller_id, product_name, category, price,
#               cost, stock_qty, rating, review_count, is_active,
#               listed_date
#   sellers   : seller_id, store_name, owner_name, email, country,
#               category, rating, total_sales, joined_date,
#               is_verified, commission_rate
#   reviews   : review_id, order_id, product_id, customer_id, rating,
#               review_title, review_text, review_date, is_verified,
#               helpful_votes
# ================================================================

import sys, pathlib, time

# ── make project root importable from any working directory ────
_root = pathlib.Path(__file__).resolve().parent
while not (_root / "config.py").exists() and _root != _root.parent:
    _root = _root.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import pandas as pd
from config import engine, DB_AVAILABLE, SQL_DIR, SCHEMA, logger


class SQLQueryRunner:
    """
    Executes SQL queries against the Supabase / PostgreSQL database.
    Returns results as pandas DataFrames.

    All queries target the 'ecommerce' schema which contains:
        orders, customers, products, sellers, reviews

    Attributes
    ----------
    schema   str           the configured schema name ('ecommerce')
    history  list[dict]    audit log of every query run this session
                           each entry: {sql_preview, rows, cols, duration_ms, status}
    """

    def __init__(self):
        self.schema  = SCHEMA
        self.history = []
        logger.info(f"SQLQueryRunner ready — schema: {self.schema} | db_available: {DB_AVAILABLE}")

    # ================================================================
    # LAYER 2 — CORE EXECUTION
    # All other methods delegate here. One implementation of all logic.
    # ================================================================

    def run(self, sql: str, params: dict = None) -> pd.DataFrame:
        """
        Execute a SQL query string and return results as a DataFrame.

        This is the single method that actually talks to the database.
        Every other method in this class delegates here — meaning all
        error handling, timing, logging, and audit recording happen
        in exactly ONE place.

        Args:
            sql     SQL query to execute. Use {schema} as a placeholder
                    for the schema name — it is substituted automatically.
                    e.g. 'SELECT * FROM {schema}.orders LIMIT 10'
            params  optional dict for parameterised queries (SQL injection safe).

        Returns:
            pd.DataFrame — always. Empty DataFrame on failure, never None.
        """
        if not DB_AVAILABLE or engine is None:
            logger.warning("[SQL] Database not available — returning empty DataFrame.")
            return pd.DataFrame()

        # Substitute {schema} placeholder so SQL files stay portable
        sql = sql.replace("{schema}", self.schema)

        start_time = time.time()

        try:
            df = pd.read_sql(sql, engine, params=params)
            duration_ms = round((time.time() - start_time) * 1000, 1)

            self.history.append({
                "sql_preview": sql[:80].strip(),
                "rows":        len(df),
                "cols":        len(df.columns),
                "duration_ms": duration_ms,
                "status":      "success",
            })
            logger.info(
                f"[SQL] Query complete — "
                f"{len(df):,} rows x {len(df.columns)} cols | {duration_ms} ms"
            )
            return df

        except Exception as e:
            self.history.append({
                "sql_preview": sql[:80].strip(),
                "rows":        0,
                "cols":        0,
                "duration_ms": round((time.time() - start_time) * 1000, 1),
                "status":      f"error: {str(e)[:100]}",
            })
            logger.error(f"[SQL] Query failed: {e}")
            return pd.DataFrame()

    # ================================================================
    # LAYER 3 — CONVENIENCE WRAPPER
    # Loads SQL from a file then delegates to run(). Never duplicates
    # execution logic — DRY principle at the method level.
    # ================================================================

    def run_file(self, filename: str) -> pd.DataFrame:
        """
        Load a .sql file from the sql/ directory and execute it.

        Args:
            filename   name of the SQL file in the sql/ directory
                       e.g. "05_extract_raw_data.sql"

        Returns:
            pd.DataFrame with query results (empty DataFrame if file not found).
        """
        sql_path = SQL_DIR / filename

        if not sql_path.exists():
            logger.error(f"[SQL] File not found: {sql_path}")
            return pd.DataFrame()

        logger.info(f"[SQL] Loading: {filename}")
        sql_text = sql_path.read_text(encoding="utf-8")
        return self.run(sql_text)

    # ================================================================
    # LAYER 4 — DOMAIN KNOWLEDGE (demo methods)
    # Mirror the four SQL sections in 05_extract_raw_data.sql.
    # Used during teaching sessions to show SQL concepts live.
    # ================================================================

    def demo_basics(self) -> None:
        """
        Section 1 — Explore each table individually.
        Row counts and distinct categorical values across all five tables.
        Mirrors the SECTION 1: BASICS queries in the SQL file.
        """
        demos = [
            (
                "Row counts across all five tables",
                f"""
                SELECT 'orders'    AS table_name, COUNT(*) AS row_count
                FROM {self.schema}.orders
                UNION ALL
                SELECT 'customers', COUNT(*) FROM {self.schema}.customers
                UNION ALL
                SELECT 'products',  COUNT(*) FROM {self.schema}.products
                UNION ALL
                SELECT 'sellers',   COUNT(*) FROM {self.schema}.sellers
                UNION ALL
                SELECT 'reviews',   COUNT(*) FROM {self.schema}.reviews
                """,
            ),
            (
                "Distinct order statuses",
                f"SELECT DISTINCT status FROM {self.schema}.orders ORDER BY status",
            ),
            (
                "Distinct payment methods",
                f"SELECT DISTINCT payment_method FROM {self.schema}.orders ORDER BY payment_method",
            ),
            (
                "Distinct customer segments",
                f"SELECT DISTINCT segment FROM {self.schema}.customers ORDER BY segment",
            ),
            (
                "Distinct product categories",
                f"SELECT DISTINCT category FROM {self.schema}.products ORDER BY category",
            ),
            (
                "Distinct seller countries",
                f"SELECT DISTINCT country FROM {self.schema}.sellers ORDER BY country",
            ),
            (
                "Review rating distribution",
                f"""
                SELECT rating, COUNT(*) AS total_reviews
                FROM {self.schema}.reviews
                GROUP BY rating
                ORDER BY rating
                """,
            ),
        ]

        for title, sql in demos:
            print(f"\n── {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    def demo_aggregation(self) -> None:
        """
        Section 2 — Aggregations.
        Revenue by seller, return rates by product category, and
        average review score per seller — exactly as the README requires.
        Mirrors the SECTION 2: AGGREGATIONS queries in the SQL file.
        """
        queries = [
            (
                "Overall revenue summary",
                f"""
                SELECT
                    COUNT(*)                                        AS total_orders,
                    SUM(total_amount)                              AS total_revenue,
                    ROUND(AVG(total_amount)::NUMERIC, 2)           AS avg_order_value,
                    SUM(shipping_cost)                             AS total_shipping,
                    COUNT(CASE WHEN is_returned THEN 1 END)        AS total_returns,
                    ROUND(
                        COUNT(CASE WHEN is_returned THEN 1 END)::NUMERIC
                        / NULLIF(COUNT(*), 0) * 100, 2
                    )                                              AS return_rate_pct
                FROM {self.schema}.orders
                """,
            ),
            (
                "Revenue by seller",
                f"""
                SELECT
                    s.store_name,
                    s.country                                      AS seller_country,
                    s.is_verified,
                    COUNT(o.order_id)                              AS total_orders,
                    SUM(o.total_amount)                            AS total_revenue,
                    ROUND(AVG(o.total_amount)::NUMERIC, 2)         AS avg_order_value,
                    COUNT(CASE WHEN o.is_returned THEN 1 END)      AS total_returns
                FROM {self.schema}.orders o
                JOIN {self.schema}.sellers s ON o.seller_id = s.seller_id
                GROUP BY s.seller_id, s.store_name, s.country, s.is_verified
                ORDER BY total_revenue DESC
                LIMIT 10
                """,
            ),
            (
                "Return rates by product category",
                f"""
                SELECT
                    p.category,
                    COUNT(o.order_id)                              AS total_orders,
                    COUNT(CASE WHEN o.is_returned THEN 1 END)      AS total_returns,
                    ROUND(
                        COUNT(CASE WHEN o.is_returned THEN 1 END)::NUMERIC
                        / NULLIF(COUNT(o.order_id), 0) * 100, 2
                    )                                              AS return_rate_pct,
                    SUM(o.total_amount)                            AS total_revenue
                FROM {self.schema}.orders o
                JOIN {self.schema}.products p ON o.product_id = p.product_id
                GROUP BY p.category
                ORDER BY return_rate_pct DESC
                """,
            ),
            (
                "Average review score per seller",
                f"""
                SELECT
                    s.store_name,
                    s.country                                      AS seller_country,
                    COUNT(r.review_id)                             AS total_reviews,
                    ROUND(AVG(r.rating)::NUMERIC, 2)               AS avg_review_score,
                    COUNT(CASE WHEN r.rating >= 4 THEN 1 END)      AS positive_reviews,
                    COUNT(CASE WHEN r.rating <= 2 THEN 1 END)      AS negative_reviews
                FROM {self.schema}.sellers s
                JOIN {self.schema}.orders o    ON s.seller_id    = o.seller_id
                JOIN {self.schema}.reviews r   ON o.order_id     = r.order_id
                GROUP BY s.seller_id, s.store_name, s.country
                ORDER BY avg_review_score DESC
                """,
            ),
            (
                "Monthly revenue trend",
                f"""
                SELECT
                    DATE_TRUNC('month', order_date)                AS month,
                    COUNT(*)                                        AS total_orders,
                    SUM(total_amount)                              AS total_revenue,
                    COUNT(CASE WHEN is_returned THEN 1 END)        AS total_returns
                FROM {self.schema}.orders
                GROUP BY month
                ORDER BY month
                """,
            ),
        ]

        for title, sql in queries:
            print(f"\n── {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    def demo_joins(self) -> None:
        """
        Section 3 — Joins.
        Five-table join producing one row per order with customer,
        product, seller, and review data.
        Mirrors the SECTION 3: JOINS queries in the SQL file.
        """
        queries = [
            (
                "Orders with customer details (top 15)",
                f"""
                SELECT
                    o.order_id,
                    o.order_date,
                    o.status,
                    o.total_amount,
                    o.is_returned,
                    c.first_name,
                    c.last_name,
                    c.segment,
                    c.country                                      AS customer_country
                FROM {self.schema}.orders o
                JOIN {self.schema}.customers c ON o.customer_id = c.customer_id
                ORDER BY o.order_date DESC
                LIMIT 15
                """,
            ),
            (
                "Orders with product and seller details (top 10)",
                f"""
                SELECT
                    o.order_id,
                    o.order_date,
                    o.quantity,
                    o.unit_price,
                    o.total_amount,
                    p.product_name,
                    p.category,
                    s.store_name,
                    s.is_verified
                FROM {self.schema}.orders o
                JOIN {self.schema}.products p ON o.product_id = p.product_id
                JOIN {self.schema}.sellers s  ON o.seller_id  = s.seller_id
                ORDER BY o.order_date DESC
                LIMIT 10
                """,
            ),
            (
                "Full five-table join — one row per order (top 10)",
                f"""
                SELECT
                    o.order_id,
                    o.order_date,
                    o.status,
                    o.total_amount,
                    o.is_returned,
                    c.first_name,
                    c.last_name,
                    c.segment,
                    p.product_name,
                    p.category,
                    s.store_name,
                    r.rating                                       AS review_rating
                FROM {self.schema}.orders o
                JOIN {self.schema}.customers c ON o.customer_id = c.customer_id
                JOIN {self.schema}.products p  ON o.product_id  = p.product_id
                JOIN {self.schema}.sellers s   ON o.seller_id   = s.seller_id
                LEFT JOIN {self.schema}.reviews r ON o.order_id = r.order_id
                ORDER BY o.order_date DESC
                LIMIT 10
                """,
            ),
            (
                "Returned orders with full context",
                f"""
                SELECT
                    o.order_id,
                    o.order_date,
                    o.total_amount,
                    c.first_name || ' ' || c.last_name             AS customer_name,
                    c.segment,
                    p.product_name,
                    p.category,
                    s.store_name,
                    r.rating                                       AS review_rating,
                    r.review_title
                FROM {self.schema}.orders o
                JOIN {self.schema}.customers c ON o.customer_id = c.customer_id
                JOIN {self.schema}.products p  ON o.product_id  = p.product_id
                JOIN {self.schema}.sellers s   ON o.seller_id   = s.seller_id
                LEFT JOIN {self.schema}.reviews r ON o.order_id = r.order_id
                WHERE o.is_returned = TRUE
                ORDER BY o.order_date DESC
                LIMIT 10
                """,
            ),
        ]

        for title, sql in queries:
            print(f"\n── {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    def demo_window_functions(self) -> None:
        """
        Section 4 — CTEs and window functions.
        CTE for customer lifetime value summary and window function
        ranking customers by total spend — exactly as the README requires.
        Mirrors the SECTION 4: CTEs & WINDOW FUNCTIONS queries.
        """
        queries = [
            (
                "CTE — Customer lifetime value summary",
                f"""
                WITH customer_ltv AS (
                    SELECT
                        c.customer_id,
                        c.first_name || ' ' || c.last_name         AS customer_name,
                        c.segment,
                        c.country,
                        COUNT(o.order_id)                          AS total_orders,
                        SUM(o.total_amount)                        AS total_spent,
                        ROUND(AVG(o.total_amount)::NUMERIC, 2)     AS avg_order_value,
                        COUNT(CASE WHEN o.is_returned THEN 1 END)  AS total_returns,
                        ROUND(AVG(r.rating)::NUMERIC, 2)           AS avg_review_score
                    FROM {self.schema}.customers c
                    JOIN {self.schema}.orders o   ON c.customer_id = o.customer_id
                    LEFT JOIN {self.schema}.reviews r ON o.order_id = r.order_id
                    GROUP BY
                        c.customer_id, c.first_name, c.last_name,
                        c.segment, c.country
                )
                SELECT * FROM customer_ltv ORDER BY total_spent DESC LIMIT 10
                """,
            ),
            (
                "Window function — Rank customers by total spend",
                f"""
                SELECT
                    c.customer_id,
                    c.first_name || ' ' || c.last_name             AS customer_name,
                    c.segment,
                    c.country,
                    SUM(o.total_amount)                            AS total_spent,
                    RANK() OVER (
                        ORDER BY SUM(o.total_amount) DESC
                    )                                              AS spend_rank
                FROM {self.schema}.customers c
                JOIN {self.schema}.orders o ON c.customer_id = o.customer_id
                GROUP BY
                    c.customer_id, c.first_name, c.last_name,
                    c.segment, c.country
                ORDER BY spend_rank
                LIMIT 20
                """,
            ),
            (
                "Window function — Rank customers by spend within each segment",
                f"""
                SELECT
                    c.first_name || ' ' || c.last_name             AS customer_name,
                    c.segment,
                    SUM(o.total_amount)                            AS total_spent,
                    RANK() OVER (
                        PARTITION BY c.segment
                        ORDER BY SUM(o.total_amount) DESC
                    )                                              AS rank_in_segment
                FROM {self.schema}.customers c
                JOIN {self.schema}.orders o ON c.customer_id = o.customer_id
                GROUP BY
                    c.customer_id, c.first_name, c.last_name, c.segment
                ORDER BY c.segment, rank_in_segment
                LIMIT 20
                """,
            ),
            (
                "CTE + Window — Month-over-month revenue growth",
                f"""
                WITH monthly_revenue AS (
                    SELECT
                        DATE_TRUNC('month', order_date)            AS month,
                        SUM(total_amount)                          AS revenue
                    FROM {self.schema}.orders
                    GROUP BY month
                )
                SELECT
                    month,
                    revenue,
                    LAG(revenue) OVER (ORDER BY month)             AS prev_month_revenue,
                    ROUND(
                        (revenue - LAG(revenue) OVER (ORDER BY month))
                        / NULLIF(LAG(revenue) OVER (ORDER BY month), 0) * 100, 2
                    )                                              AS pct_growth
                FROM monthly_revenue
                ORDER BY month
                """,
            ),
        ]

        for title, sql in queries:
            print(f"\n── {title}:")
            df = self.run(sql)
            if not df.empty:
                print(df.to_string(index=False))

    # ================================================================
    # DUNDER METHODS
    # ================================================================

    def __str__(self) -> str:
        return (
            f"SQLQueryRunner("
            f"schema={self.schema!r}, "
            f"queries_run={len(self.history)})"
        )

    def __repr__(self) -> str:
        return f"SQLQueryRunner(schema={self.schema!r})"