# ================================================================
# src/data_extractor.py
# ================================================================
# ShopStream Global
# The Darko Method 2026
#
# CONTEXT:
#   SQLQueryRunner can run ANY query.
#   DataExtractor runs ONE specific query: the production extraction
#   query in sql/05_extract_raw_data.sql.
#
#   DataExtractor is the DELIVERY of this project.
#   Its output — raw-data.csv — is the INPUT to Module 05 ETL.
#
# SINGLE RESPONSIBILITY:
#   Connect to the ecommerce database, run the extraction SQL query,
#   load the results into a pandas DataFrame, and save it as
#   raw-data.csv. Nothing more. Nothing less.
#
# THE PIPELINE CONNECTION:
#   DataExtractor --> data/raw-data.csv --> Module 05 ETLPipeline
#
# JOIN STRUCTURE:
#   orders (anchor)
#     INNER JOIN customers   ON orders.customer_id = customers.customer_id
#     INNER JOIN products    ON orders.product_id  = products.product_id
#     INNER JOIN sellers     ON orders.seller_id   = sellers.seller_id
#     LEFT  JOIN reviews     ON orders.order_id    = reviews.order_id
#
#   reviews is a LEFT JOIN because not every order has a review.
#   All other joins are INNER — every order must have a customer,
#   a product, and a seller.
#
# ALIAS CONVENTIONS:
#   customers.rating          -> product_rating   (avoids collision with sellers.rating)
#   sellers.rating            -> seller_rating    (avoids collision with reviews.rating)
#   reviews.rating            -> review_rating    (avoids collision with sellers.rating)
#   customers.country         -> customer_country (avoids collision with sellers.country)
#   sellers.country           -> seller_country
#   customers.is_active       -> customer_is_active
#   products.is_active        -> product_is_active
#
# OUTPUT COLUMNS (38 total):
#   From orders (14):
#     order_id, customer_id, seller_id, product_id, order_date,
#     quantity, unit_price, discount_pct, total_amount, shipping_cost,
#     payment_method, order_status, delivery_date, is_returned
#   From customers (8):
#     first_name, last_name, customer_country, customer_city,
#     joined_date, total_orders, total_spent, segment
#   From products (6):
#     product_name, category, product_price, product_cost,
#     product_rating, stock_qty
#   From sellers (5):
#     store_name, seller_country, seller_rating,
#     is_verified, commission_rate
#   From reviews (5, LEFT JOIN — may be NULL):
#     review_id, review_rating, review_date,
#     is_verified_review, helpful_votes
# ================================================================

import sys, pathlib

_root = pathlib.Path(__file__).resolve().parent
while not (_root / "config.py").exists() and _root != _root.parent:
    _root = _root.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import pandas as pd
from config import SCHEMA, RAW_DATA_PATH, DB_AVAILABLE, logger
from src.query_runner import SQLQueryRunner


class DataExtractor:
    """
    Runs the production extraction query and saves data/raw-data.csv.

    This class has one job: extract the data and save it.
    SQLQueryRunner handles connection and execution.
    DataExtractor handles the business logic of which query to run.

    The extraction query joins all five ecommerce tables:
        orders → customers  (customer_id, INNER JOIN)
        orders → products   (product_id,  INNER JOIN)
        orders → sellers    (seller_id,   INNER JOIN)
        orders → reviews    (order_id,    LEFT JOIN)

    Output: 38 aliased columns ready for Module 05 ETL.
    """

    # All 38 output column names — used by report() and tests
    OUTPUT_COLUMNS = [
        # orders (14)
        "order_id", "customer_id", "seller_id", "product_id",
        "order_date", "quantity", "unit_price", "discount_pct",
        "total_amount", "shipping_cost", "payment_method",
        "order_status", "delivery_date", "is_returned",
        # customers (8)
        "first_name", "last_name", "customer_country", "customer_city",
        "joined_date", "total_orders", "total_spent", "segment",
        # products (6)
        "product_name", "category", "product_price", "product_cost",
        "product_rating", "stock_qty",
        # sellers (5)
        "store_name", "seller_country", "seller_rating",
        "is_verified", "commission_rate",
        # reviews (5, LEFT JOIN — may be NULL)
        "review_id", "review_rating", "review_date",
        "is_verified_review", "helpful_votes",
    ]

    def __init__(self):
        self.schema  = SCHEMA
        self.runner  = SQLQueryRunner()
        self.raw_df  = None       # populated by extract()
        self._status = "ready"    # state machine: ready -> extracted -> saved

    # ================================================================
    # PUBLIC METHODS — pipeline chain: extract().save().report()
    # ================================================================

    def extract(self) -> "DataExtractor":
        """
        Run sql/05_extract_raw_data.sql and load results into self.raw_df.

        Falls back to synthetic ecommerce data if the database is
        unavailable, so Module 05 can still be demonstrated offline.

        Returns self to enable method chaining.
        """
        logger.info(f"[EXTRACT] Starting extraction — schema: {self.schema}")

        if DB_AVAILABLE:
            # Primary path: run from the .sql file (SQL stays in SQL files)
            self.raw_df = self.runner.run_file("05_extract_raw_data.sql")
        else:
            logger.warning("[EXTRACT] DB unavailable — generating synthetic raw data")
            self.raw_df = self._synthetic_raw_data()

        # Safety net — query may succeed but return 0 rows
        if self.raw_df is None or len(self.raw_df) == 0:
            logger.warning("[EXTRACT] Query returned 0 rows — using synthetic data")
            self.raw_df = self._synthetic_raw_data()

        self._status = "extracted"
        logger.info(
            f"[EXTRACT] {len(self.raw_df):,} rows x "
            f"{self.raw_df.shape[1]} columns extracted"
        )
        return self

    def save(self) -> "DataExtractor":
        """
        Save self.raw_df to data/raw-data.csv.
        This file is the input to Module 05 ETL.

        Returns self to enable method chaining.
        """
        if self.raw_df is None or len(self.raw_df) == 0:
            logger.error("[EXTRACT] No data to save. Run extract() first.")
            return self

        self.raw_df.to_csv(RAW_DATA_PATH, index=False, encoding="utf-8")
        file_size_kb = RAW_DATA_PATH.stat().st_size / 1024
        logger.info(
            f"[EXTRACT] Saved {len(self.raw_df):,} rows to "
            f"{RAW_DATA_PATH.name} ({file_size_kb:.1f} KB)"
        )
        self._status = "saved"
        return self

    def report(self) -> None:
        """
        Print a human-readable extraction summary to the terminal.

        Uses print() not logger — this is intentional. report() is
        formatted output for the analyst, not a system log entry.
        """
        if self.raw_df is None:
            print("No data extracted. Run extract() first.")
            return

        print()
        print("=" * 60)
        print("  P03 ECOMMERCE — EXTRACTION COMPLETE")
        print(f"  Schema : {self.schema.upper()}")
        print("=" * 60)
        print(f"  Rows extracted       : {len(self.raw_df):,}")
        print(f"  Columns              : {self.raw_df.shape[1]}")
        print(f"  Output file          : {RAW_DATA_PATH.name}")
        if RAW_DATA_PATH.exists():
            print(f"  File size            : {RAW_DATA_PATH.stat().st_size / 1024:.1f} KB")
        print()

        # ── NULL detection ─────────────────────────────────────────────
        # review_* columns are expected to have NULLs (LEFT JOIN).
        # NULLs in any other column are worth noting for Module 05.
        print("  DATA QUALITY IN RAW DATA (Module 05 will clean these):")
        nulls     = self.raw_df.isna().sum()
        null_cols = nulls[nulls > 0]
        if not null_cols.empty:
            for col in null_cols.index:
                pct  = round(null_cols[col] / len(self.raw_df) * 100, 1)
                note = " ← expected (LEFT JOIN)" if col.startswith("review") or col == "delivery_date" else ""
                print(f"    NULL {col}: {null_cols[col]:,} rows ({pct}%){note}")
        else:
            print("    No NULL values detected.")

        # ── Business metrics preview ───────────────────────────────────
        if "total_amount" in self.raw_df.columns:
            total_rev = self.raw_df["total_amount"].sum()
            avg_order = self.raw_df["total_amount"].mean()
            print(f"\n  Total revenue (extract) : ${total_rev:,.2f}")
            print(f"  Avg order value         : ${avg_order:,.2f}")

        if "is_returned" in self.raw_df.columns:
            returns    = self.raw_df["is_returned"].sum()
            return_pct = returns / len(self.raw_df) * 100
            print(f"  Total returns           : {returns:,} ({return_pct:.1f}%)")

        if "review_rating" in self.raw_df.columns:
            avg_rating = self.raw_df["review_rating"].mean()
            reviewed   = self.raw_df["review_rating"].notna().sum()
            print(f"  Orders with reviews     : {reviewed:,}")
            print(f"  Avg review rating       : {avg_rating:.2f}")

        print()
        print("  NEXT STEP: Copy data/raw-data.csv to Module 05 and run:")
        print("    python module-05-data-engineering-and-etl/run.py")
        print("=" * 60)

    # ================================================================
    # PRIVATE METHOD — synthetic data fallback
    # ================================================================

    @staticmethod
    def _synthetic_raw_data(n: int = 300) -> pd.DataFrame:
        """
        Generate synthetic ecommerce data matching the extraction output.

        Column names exactly match the aliased SQL extract (OUTPUT_COLUMNS).
        Seeds ensure reproducibility — same seed = same data every run.

        Args:
            n   number of rows to generate (default 300)

        Returns:
            pd.DataFrame with n rows and 38 columns
        """
        import random
        random.seed(42)

        # Reference data derived from the real schema DISTINCT values
        segments      = ["Premium", "Standard", "Budget", "VIP"]
        categories    = ["Electronics", "Clothing", "Home & Garden",
                         "Books", "Sports", "Toys", "Beauty"]
        pay_methods   = ["Credit Card", "Debit Card", "PayPal",
                         "Bank Transfer", "Crypto"]
        order_statuses = ["Delivered", "Delivered", "Delivered",
                          "Shipped", "Processing", "Cancelled"]
        countries_cust = ["Ghana", "Nigeria", "Kenya", "South Africa", "UK"]
        countries_sell = ["Ghana", "Nigeria", "UK", "USA", "Germany"]
        cities        = ["Accra", "Lagos", "Nairobi", "Cape Town",
                         "London", None]
        stores        = [
            (1, "TechHub Store",     "Ghana",   0.0500),
            (2, "FashionFirst",      "Nigeria", 0.0750),
            (3, "HomeEssentials",    "UK",      0.0600),
            (4, "BookWorld",         "Ghana",   0.0400),
            (5, "SportsPro",         "USA",     0.0800),
        ]
        first_names   = ["Ama", "Kofi", "Akua", "Kwame", "Abena",
                         "Yaw", "Efua", "Kojo", "James", "Sarah"]
        last_names    = ["Asante", "Mensah", "Boateng", "Darko",
                         "Osei", "Adjei", "Smith", "Jones"]

        rows = []
        for i in range(1, n + 1):
            store       = random.choice(stores)
            category    = random.choice(categories)
            price       = round(random.uniform(5.0, 800.0), 2)
            cost        = round(price * random.uniform(0.4, 0.7), 2)
            qty         = random.randint(1, 5)
            disc        = round(random.choice([0, 0, 0, 5, 10, 15, 20]), 2)
            unit_price  = round(price * (1 - disc / 100), 2)
            total       = round(unit_price * qty, 2)
            shipping    = round(random.uniform(0, 25), 2)
            is_returned = random.random() < 0.08   # 8% return rate
            has_review  = random.random() > 0.20   # 80% of orders reviewed
            year        = random.randint(2022, 2024)
            month       = random.randint(1, 12)
            day         = random.randint(1, 28)
            o_status    = random.choice(order_statuses)

            rows.append({
                # orders
                "order_id":          i,
                "customer_id":       random.randint(1, 100),
                "seller_id":         store[0],
                "product_id":        random.randint(1, 50),
                "order_date":        f"{year}-{month:02d}-{day:02d}",
                "quantity":          qty,
                "unit_price":        unit_price,
                "discount_pct":      disc,
                "total_amount":      total,
                "shipping_cost":     shipping,
                "payment_method":    random.choice(pay_methods),
                "order_status":      o_status,
                "delivery_date":     (
                    f"{year}-{month:02d}-{min(day + 5, 28):02d}"
                    if o_status == "Delivered" else None
                ),
                "is_returned":       is_returned,
                # customers
                "first_name":        random.choice(first_names),
                "last_name":         random.choice(last_names),
                "customer_country":  random.choice(countries_cust),
                "customer_city":     random.choice(cities),
                "joined_date":       f"202{random.randint(0, 3)}-{random.randint(1,12):02d}-01",
                "total_orders":      random.randint(1, 30),
                "total_spent":       round(random.uniform(50, 5000), 2),
                "segment":           random.choice(segments),
                # products
                "product_name":      f"{category} Item {random.randint(100, 999)}",
                "category":          category,
                "product_price":     price,
                "product_cost":      cost,
                "product_rating":    round(random.uniform(1.0, 5.0), 2),
                "stock_qty":         random.randint(0, 500),
                # sellers
                "store_name":        store[1],
                "seller_country":    store[2],
                "seller_rating":     round(random.uniform(2.5, 5.0), 2),
                "is_verified":       random.random() > 0.20,
                "commission_rate":   store[3],
                # reviews (LEFT JOIN — 20% chance of NULL)
                "review_id":         1000 + i if has_review else None,
                "review_rating":     random.randint(1, 5) if has_review else None,
                "review_date":       (
                    f"{year}-{month:02d}-{min(day + 7, 28):02d}"
                    if has_review else None
                ),
                "is_verified_review": (
                    random.random() > 0.10 if has_review else None
                ),
                "helpful_votes":     (
                    random.randint(0, 50) if has_review else None
                ),
            })

        return pd.DataFrame(rows)

    # ================================================================
    # DUNDER METHODS
    # ================================================================

    def __str__(self) -> str:
        return f"DataExtractor(schema={self.schema!r}, status={self._status!r})"

    def __repr__(self) -> str:
        return f"DataExtractor(schema={self.schema!r})"