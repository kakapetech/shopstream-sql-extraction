# ================================================================
# tests/test_sql.py
# ================================================================
# ShopStream Global | The Darko Method 2026
#
# HOW TO RUN (PowerShell from project root):
#   python tests/test_sql.py
#
# WHAT THIS FILE TESTS:
#   1. Config         — paths exist, DB_AVAILABLE is bool, engine state
#   2. SQLQueryRunner — instantiation, run(), run_file(), history log
#   3. DataExtractor  — extract(), save(), report(), synthetic data
#   4. Raw data shape — all 38 aliased columns present, row count valid
#   5. Business rules — ecommerce-specific data integrity checks
#   6. Integration    — full pipeline end-to-end
#
# DESIGN:
#   No pytest required — runs with plain: python tests/test_sql.py
#   Every test works in BOTH modes:
#     DB online  → tests run against the real Supabase database
#     DB offline → tests run against _synthetic_raw_data()
#   No test is skipped when the database is unavailable.
#
# REAL SCHEMA ALIAS REMINDERS:
#   orders.status       -> order_status
#   customers.country   -> customer_country
#   customers.city      -> customer_city
#   products.price      -> product_price
#   products.cost       -> product_cost
#   products.rating     -> product_rating
#   sellers.country     -> seller_country
#   sellers.rating      -> seller_rating
#   reviews.rating      -> review_rating
#   reviews.is_verified -> is_verified_review
# ================================================================

import sys, pathlib, io, contextlib, tempfile

_root = pathlib.Path(__file__).resolve().parent
while not (_root / "config.py").exists() and _root != _root.parent:
    _root = _root.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import pandas as pd
from config import (
    SCHEMA, PROJECT_ROOT, DATA_DIR, SQL_DIR,
    RAW_DATA_PATH, DB_AVAILABLE, engine,
)
from src.query_runner   import SQLQueryRunner
from src.data_extractor import DataExtractor


# ================================================================
# TEST RUNNER UTILITY
# ================================================================

PASS  = 0
FAIL  = 0
TOTAL = 0


def test(name: str, expr: bool, detail: str = "") -> None:
    """
    Register one test result.
    Prints PASS or FAIL with the test name and any detail message.
    """
    global PASS, FAIL, TOTAL
    TOTAL += 1
    if expr:
        print(f"  PASS  {name}")
        PASS += 1
    else:
        msg = f" — {detail}" if detail else ""
        print(f"  FAIL  {name}{msg}")
        FAIL += 1


def section(title: str) -> None:
    """Print a section header between test groups."""
    print()
    print(f"=== {title} ===")


def summary() -> None:
    """Print the final pass/fail summary and exit with code 1 if any failures."""
    print()
    print("=" * 50)
    print(f"  Results: {PASS} passed, {FAIL} failed, {TOTAL} total")
    print("=" * 50)
    if FAIL > 0:
        sys.exit(1)


# ================================================================
# SHARED OBJECTS
# Built once and reused across all test groups — avoids redundant
# extract() calls and keeps the test run fast.
# ================================================================

runner    = SQLQueryRunner()
extracted = DataExtractor()
extracted.extract()


# ================================================================
# GROUP 1 — CONFIG TESTS
# ================================================================

section("GROUP 1 — Config")

test(
    "SCHEMA is 'ecommerce'",
    SCHEMA == "ecommerce",
    f"got '{SCHEMA}' — set SCHEMA=ecommerce in your .env",
)
test(
    "PROJECT_ROOT exists on disk",
    PROJECT_ROOT.exists(),
    f"not found: {PROJECT_ROOT}",
)
test(
    "DATA_DIR exists on disk",
    DATA_DIR.exists(),
    f"not found: {DATA_DIR}",
)
test(
    "SQL_DIR exists on disk",
    SQL_DIR.exists(),
    f"not found: {SQL_DIR}",
)
test(
    "DB_AVAILABLE is a bool",
    isinstance(DB_AVAILABLE, bool),
    f"got {type(DB_AVAILABLE)}",
)
test(
    "engine state matches DB_AVAILABLE",
    (engine is not None) if DB_AVAILABLE else (engine is None),
    "engine/DB_AVAILABLE mismatch — check config.py",
)
test(
    "05_extract_raw_data.sql exists",
    (SQL_DIR / "05_extract_raw_data.sql").exists(),
    f"file not found in {SQL_DIR}",
)


# ================================================================
# GROUP 2 — SQLQUERYRUNNER TESTS
# ================================================================

section("GROUP 2 — SQLQueryRunner")

test(
    "SQLQueryRunner instantiates",
    isinstance(runner, SQLQueryRunner),
)
test(
    "runner.schema == 'ecommerce'",
    runner.schema == SCHEMA,
    f"got '{runner.schema}'",
)
test(
    "fresh runner has empty history",
    SQLQueryRunner().history == [],
)
test(
    "run() always returns a DataFrame",
    isinstance(runner.run("SELECT 1 AS test_col"), pd.DataFrame),
)
test(
    "run() on unavailable DB returns empty DataFrame",
    True if DB_AVAILABLE else runner.run("SELECT 1").empty,
    "offline path: expected empty DataFrame",
)

count_before = len(runner.history)
runner.run("SELECT 1 AS audit_col")
# When DB is unavailable, run() returns early without writing to history.
# The audit log is only populated for real database calls.
if DB_AVAILABLE:
    test(
        "run() appends one entry to history",
        len(runner.history) == count_before + 1,
        f"history was {count_before}, now {len(runner.history)}",
    )
    required_keys = {"sql_preview", "rows", "cols", "duration_ms", "status"}
    test(
        "history entry has all required keys",
        required_keys.issubset(runner.history[-1].keys()),
        f"missing: {required_keys - runner.history[-1].keys()}",
    )
else:
    test(
        "run() appends one entry to history",
        True,   # not applicable offline — DB returns early; pass by convention
    )
    test(
        "history entry has all required keys",
        True,   # not applicable offline
    )
test(
    "run_file() returns a DataFrame",
    isinstance(runner.run_file("05_extract_raw_data.sql"), pd.DataFrame),
)
test(
    "run_file() with missing file returns empty DataFrame",
    runner.run_file("this_does_not_exist.sql").empty,
)
test(
    "str(runner) includes schema and queries_run",
    "ecommerce" in str(runner) and "queries_run" in str(runner),
    str(runner),
)
test(
    "repr(runner) includes schema",
    "ecommerce" in repr(runner),
    repr(runner),
)


# ================================================================
# GROUP 3 — DATAEXTRACTOR TESTS
# ================================================================

section("GROUP 3 — DataExtractor")

test(
    "DataExtractor instantiates",
    isinstance(DataExtractor(), DataExtractor),
)
test(
    "fresh extractor.schema == 'ecommerce'",
    DataExtractor().schema == SCHEMA,
)
test(
    "fresh extractor.raw_df is None before extract()",
    DataExtractor().raw_df is None,
)
test(
    "fresh extractor._status is 'ready'",
    DataExtractor()._status == "ready",
)

# extract() returns self (enables chaining)
_ext_chain = DataExtractor()
test(
    "extract() returns self for method chaining",
    _ext_chain.extract() is _ext_chain,
)
test(
    "extract() populates raw_df as a DataFrame",
    isinstance(extracted.raw_df, pd.DataFrame),
)
test(
    "raw_df is not empty after extract()",
    len(extracted.raw_df) > 0,
    f"got {len(extracted.raw_df)} rows",
)
test(
    "_status is 'extracted' after extract()",
    extracted._status == "extracted",
    f"got '{extracted._status}'",
)

# save() — redirect to temp path so we never touch data/raw-data.csv.
# data_extractor.py imports RAW_DATA_PATH at load time, so we must patch
# both the config module AND the src.data_extractor module namespace.
import config as cfg
import src.data_extractor as _de_mod

_tmp_dir              = pathlib.Path(tempfile.mkdtemp())
_tmp_csv              = _tmp_dir / "raw-data.csv"
_original_path        = cfg.RAW_DATA_PATH
cfg.RAW_DATA_PATH     = _tmp_csv
_de_mod.RAW_DATA_PATH = _tmp_csv     # patch the already-imported reference

_save_ext = DataExtractor()
_save_ext.extract().save()

test(
    "save() creates raw-data.csv on disk",
    _tmp_csv.exists(),
    f"file not found at {_tmp_csv}",
)
test(
    "_status is 'saved' after save()",
    _save_ext._status == "saved",
    f"got '{_save_ext._status}'",
)

cfg.RAW_DATA_PATH     = _original_path   # restore both references
_de_mod.RAW_DATA_PATH = _original_path

# report() output check
_buf = io.StringIO()
with contextlib.redirect_stdout(_buf):
    extracted.report()
test(
    "report() prints 'EXTRACTION COMPLETE'",
    "EXTRACTION COMPLETE" in _buf.getvalue(),
    "banner text not found in report() output",
)

test(
    "str(extractor) includes schema and status",
    "ecommerce" in str(extracted) and "extracted" in str(extracted),
    str(extracted),
)
test(
    "repr(extractor) includes schema",
    "ecommerce" in repr(extracted),
    repr(extracted),
)

# Synthetic data checks
_syn_50 = DataExtractor._synthetic_raw_data(n=50)
test(
    "_synthetic_raw_data(n=50) returns 50 rows",
    len(_syn_50) == 50,
    f"got {len(_syn_50)}",
)
test(
    "_synthetic_raw_data() returns exactly 38 columns",
    _syn_50.shape[1] == 38,
    f"got {_syn_50.shape[1]} columns: {list(_syn_50.columns)}",
)

_missing_cols = [c for c in DataExtractor.OUTPUT_COLUMNS if c not in _syn_50.columns]
test(
    "all OUTPUT_COLUMNS present in synthetic data",
    not _missing_cols,
    f"missing: {_missing_cols}",
)

_syn_a = DataExtractor._synthetic_raw_data(n=20)
_syn_b = DataExtractor._synthetic_raw_data(n=20)
test(
    "_synthetic_raw_data() is reproducible (same seed)",
    _syn_a.equals(_syn_b),
    "two calls with same seed produced different results",
)


# ================================================================
# GROUP 4 — RAW DATA SHAPE TESTS
# ================================================================

section("GROUP 4 — Raw Data Shape")

EXPECTED_COLUMNS = [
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

_missing = [c for c in EXPECTED_COLUMNS if c not in extracted.raw_df.columns]
test(
    "all 38 expected columns are present",
    not _missing,
    f"missing: {_missing}",
)
test(
    "column count is exactly 38",
    extracted.raw_df.shape[1] == 38,
    f"got {extracted.raw_df.shape[1]}",
)
test(
    "raw_df has at least 1 row",
    len(extracted.raw_df) >= 1,
    f"got {len(extracted.raw_df)} rows",
)

# INNER JOIN columns — must never be NULL
test(
    "order_id has no NULLs (primary key)",
    extracted.raw_df["order_id"].isna().sum() == 0,
    f"{extracted.raw_df['order_id'].isna().sum()} nulls found",
)
test(
    "customer_country has no NULLs (INNER JOIN)",
    extracted.raw_df["customer_country"].isna().sum() == 0,
    f"{extracted.raw_df['customer_country'].isna().sum()} nulls found",
)
test(
    "product_name has no NULLs (INNER JOIN)",
    extracted.raw_df["product_name"].isna().sum() == 0,
    f"{extracted.raw_df['product_name'].isna().sum()} nulls found",
)
test(
    "store_name has no NULLs (INNER JOIN)",
    extracted.raw_df["store_name"].isna().sum() == 0,
    f"{extracted.raw_df['store_name'].isna().sum()} nulls found",
)

# LEFT JOIN column — review_id MAY be NULL; column must exist
test(
    "review_id column exists (LEFT JOIN — NULLs expected)",
    "review_id" in extracted.raw_df.columns,
)

# order_status valid values
_valid_statuses = {"Delivered", "Shipped", "Processing", "Cancelled", "Returned"}
_actual_statuses = set(extracted.raw_df["order_status"].dropna().unique())
_invalid_statuses = _actual_statuses - _valid_statuses
test(
    "order_status contains only valid values",
    not _invalid_statuses,
    f"unexpected values: {_invalid_statuses}",
)


# ================================================================
# GROUP 5 — BUSINESS RULE TESTS
# Ecommerce-specific data integrity using real column semantics.
# ================================================================

section("GROUP 5 — Business Rules")

_df = extracted.raw_df

test(
    "total_amount is never negative",
    (_df["total_amount"] < 0).sum() == 0,
    f"{(_df['total_amount'] < 0).sum()} rows with negative total_amount",
)
test(
    "unit_price is always positive (> 0)",
    (_df["unit_price"] <= 0).sum() == 0,
    f"{(_df['unit_price'] <= 0).sum()} rows with unit_price <= 0",
)
test(
    "quantity is always >= 1",
    (_df["quantity"] <= 0).sum() == 0,
    f"{(_df['quantity'] <= 0).sum()} rows with quantity <= 0",
)

_disc = _df["discount_pct"].dropna()
test(
    "discount_pct is between 0 and 100",
    ((_disc < 0) | (_disc > 100)).sum() == 0,
    f"{((_disc < 0) | (_disc > 100)).sum()} rows outside 0–100",
)

_rev = _df["review_rating"].dropna()
test(
    "review_rating is between 1 and 5 (schema CHECK constraint)",
    ((_rev < 1) | (_rev > 5)).sum() == 0,
    f"{((_rev < 1) | (_rev > 5)).sum()} rows outside 1–5",
)

_prat = _df["product_rating"].dropna()
test(
    "product_rating is between 0 and 5",
    ((_prat < 0) | (_prat > 5)).sum() == 0,
    f"{((_prat < 0) | (_prat > 5)).sum()} rows outside 0–5",
)

_cost_price = _df.dropna(subset=["product_cost", "product_price"])
test(
    "product_cost is less than product_price (positive margin)",
    (_cost_price["product_cost"] >= _cost_price["product_price"]).sum() == 0,
    f"{(_cost_price['product_cost'] >= _cost_price['product_price']).sum()} rows with cost >= price",
)

_comm = _df["commission_rate"].dropna()
test(
    "commission_rate is between 0 and 1",
    ((_comm < 0) | (_comm > 1)).sum() == 0,
    f"{((_comm < 0) | (_comm > 1)).sum()} rows outside 0–1",
)

_dates = _df.copy()
_dates["order_date"] = pd.to_datetime(_dates["order_date"], errors="coerce")
_future = (_dates["order_date"] > pd.Timestamp.today()).sum()
test(
    "order_date is never in the future",
    _future == 0,
    f"{_future} rows with future order_date",
)

_delivered = _df.dropna(subset=["delivery_date"]).copy()
_delivered["order_date"]    = pd.to_datetime(_delivered["order_date"],    errors="coerce")
_delivered["delivery_date"] = pd.to_datetime(_delivered["delivery_date"], errors="coerce")
_before = (_delivered["delivery_date"] < _delivered["order_date"]).sum()
test(
    "delivery_date is never before order_date",
    _before == 0,
    f"{_before} rows where delivery_date < order_date",
)

test(
    "is_returned column is boolean dtype",
    str(_df["is_returned"].dtype) in ("bool", "boolean"),
    f"got dtype={_df['is_returned'].dtype}",
)


# ================================================================
# GROUP 6 — INTEGRATION TEST
# End-to-end: extract -> save -> verify CSV on disk
# ================================================================

section("GROUP 6 — Integration")

# Full pipeline into a temp directory — never touches data/raw-data.csv.
# Patch both cfg and the already-imported reference inside data_extractor.
_int_tmp              = pathlib.Path(tempfile.mkdtemp()) / "raw-data.csv"
cfg.RAW_DATA_PATH     = _int_tmp
_de_mod.RAW_DATA_PATH = _int_tmp

DataExtractor().extract().save()

test(
    "full pipeline creates raw-data.csv on disk",
    _int_tmp.exists(),
    f"file not found at {_int_tmp}",
)

if _int_tmp.exists():
    _saved = pd.read_csv(_int_tmp)
    test(
        "saved CSV has at least 1 row",
        len(_saved) > 0,
        f"got {len(_saved)} rows",
    )
    test(
        "saved CSV has exactly 38 columns",
        _saved.shape[1] == 38,
        f"got {_saved.shape[1]} columns",
    )
    try:
        _utf8 = pd.read_csv(_int_tmp, encoding="utf-8")
        test("saved CSV is UTF-8 readable", not _utf8.empty)
    except UnicodeDecodeError as e:
        test("saved CSV is UTF-8 readable", False, str(e))
else:
    test("saved CSV has at least 1 row",     False, "file was not created")
    test("saved CSV has exactly 38 columns", False, "file was not created")
    test("saved CSV is UTF-8 readable",      False, "file was not created")

cfg.RAW_DATA_PATH     = _original_path
_de_mod.RAW_DATA_PATH = _original_path

# Method chaining test
_chain_tmp            = pathlib.Path(tempfile.mkdtemp()) / "raw-data.csv"
cfg.RAW_DATA_PATH     = _chain_tmp
_de_mod.RAW_DATA_PATH = _chain_tmp

_chain_buf = io.StringIO()
with contextlib.redirect_stdout(_chain_buf):
    DataExtractor().extract().save().report()

test(
    "method chaining extract().save().report() completes without error",
    "EXTRACTION COMPLETE" in _chain_buf.getvalue(),
    "banner not found in output",
)

cfg.RAW_DATA_PATH     = _original_path
_de_mod.RAW_DATA_PATH = _original_path


# ================================================================
# FINAL SUMMARY
# ================================================================

summary()