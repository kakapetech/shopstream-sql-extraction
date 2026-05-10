# ================================================================
# run.py — P03 Ecommerce SQL | Entry Point
# ================================================================
# ShopStream Global | The Darko Method 2026
#
# python run.py
#
# WHAT HAPPENS:
#   1. Demo SQL concepts live in the terminal:
#        basics -> aggregation -> joins -> window functions
#   2. Run the full extraction query (05_extract_raw_data.sql)
#      joining ecommerce.orders + customers + products
#      + sellers + reviews
#   3. Save raw-data.csv to data/  <- deliverable for Module 05 ETL
# ================================================================

import sys, pathlib

# run.py lives at the project root — config.py is in the same directory.
# No while loop needed: .parent already points at the project root.
_root = pathlib.Path(__file__).resolve().parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from config import SCHEMA, DB_AVAILABLE, logger
from src.query_runner   import SQLQueryRunner
from src.data_extractor import DataExtractor


def main() -> None:
    # ── Startup announcement ──────────────────────────────────────────
    # Runs before a single query executes.
    # Answers: what pipeline, which schema, is the DB live?
    logger.info("=" * 60)
    logger.info("  P03 ECOMMERCE SQL — THE DARKO METHOD 2026")
    logger.info(f"  Project      : P03 Ecommerce SQL")
    logger.info(f"  Schema       : {SCHEMA}")
    logger.info(f"  DB Available : {DB_AVAILABLE}")
    logger.info("=" * 60)

    # One SQLQueryRunner instance — created once and reused for all demos.
    # self.history accumulates all four demo runs in a single audit log.
    runner = SQLQueryRunner()

    # ── DEMO 1: Basics — row counts and distinct values ───────────────
    print("\n── DEMO 1: Basic SELECT, DISTINCT, and Row Counts")
    runner.demo_basics()

    # ── DEMO 2: Aggregations — revenue, return rates, review scores ───
    print("\n── DEMO 2: Aggregations — Revenue by Seller, Return Rates by Category, Avg Review Score")
    runner.demo_aggregation()

    # ── DEMO 3: Joins — orders + customers + products + sellers + reviews
    print("\n── DEMO 3: JOINs — Five-Table Join: Orders, Customers, Products, Sellers, Reviews")
    runner.demo_joins()

    # ── DEMO 4: CTEs and window functions ─────────────────────────────
    print("\n── DEMO 4: CTEs and Window Functions — Customer LTV and Spend Rankings")
    runner.demo_window_functions()

    # ── Production extraction — the real deliverable ──────────────────
    # This is the REAL deliverable — produces raw-data.csv for Module 05.
    # DataExtractor().extract().save().report() reads as a sentence:
    #   Create an extractor → extract the data → save it → report on it.
    logger.info("\n[EXTRACT] Starting production extraction...")
    DataExtractor().extract().save().report()


if __name__ == "__main__":
    main()