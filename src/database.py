"""
database.py
===========
SQLite database layer using SQLAlchemy Core.

Responsibilities:
  - Define schema (tables + indexes)
  - Bulk-insert cleaned DataFrames
  - Provide a single get_engine() factory used by all other modules
  - Never own business logic — that lives in analytics.py

Design decisions:
  - SQLAlchemy Core (not ORM) — lightweight, no model classes needed
  - pandas.to_sql() with if_exists='replace' for idempotent reloads
  - Indexes on all foreign keys and frequently filtered columns
  - WAL journal mode for better read concurrency with Streamlit
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from sqlalchemy import create_engine, text, Engine

from src.config import DATABASE_DIR, DATABASE_URL


# ---------------------------------------------------------------------------
# Engine factory
# ---------------------------------------------------------------------------

def get_engine() -> Engine:
    """
    Create and return a SQLAlchemy engine for the SQLite database.

    The engine is not a connection — it's a factory for connections.
    SQLAlchemy handles connection pooling automatically.

    Returns:
        SQLAlchemy Engine instance.
    """
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)
    engine = create_engine(DATABASE_URL, echo=False)

    # Enable WAL mode for better concurrent read performance
    with engine.connect() as conn:
        conn.execute(text("PRAGMA journal_mode=WAL;"))
        conn.execute(text("PRAGMA foreign_keys=ON;"))
        table_count = conn.execute(text("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='products';")).scalar()
        if not table_count:
            # Auto-initialize database on first run if empty (e.g. fresh Streamlit Community Cloud deployment)
            import subprocess
            from src.config import RAW_DATA_DIR
            if not (RAW_DATA_DIR / "products.csv").exists():
                subprocess.run([sys.executable, "generate_data.py"], check=True)
            from src.etl import run_etl
            cleaned = run_etl()
            load_all_tables(cleaned, engine)
            create_indexes(engine)

    return engine


# ---------------------------------------------------------------------------
# Schema creation (indexes)
# ---------------------------------------------------------------------------

# SQL index definitions — created after pandas.to_sql() builds the tables
INDEX_DEFINITIONS: list[str] = [
    # Products
    "CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);",
    "CREATE INDEX IF NOT EXISTS idx_products_is_active ON products(is_active);",
    # Suppliers
    "CREATE INDEX IF NOT EXISTS idx_suppliers_country ON suppliers(country);",
    "CREATE INDEX IF NOT EXISTS idx_suppliers_active ON suppliers(is_active);",
    # Inventory (FK indexes + stock_status for low-stock queries)
    "CREATE INDEX IF NOT EXISTS idx_inventory_product ON inventory(product_id);",
    "CREATE INDEX IF NOT EXISTS idx_inventory_warehouse ON inventory(warehouse_id);",
    "CREATE INDEX IF NOT EXISTS idx_inventory_status ON inventory(stock_status);",
    # Orders (FK + date for time-series queries)
    "CREATE INDEX IF NOT EXISTS idx_orders_product ON orders(product_id);",
    "CREATE INDEX IF NOT EXISTS idx_orders_supplier ON orders(supplier_id);",
    "CREATE INDEX IF NOT EXISTS idx_orders_warehouse ON orders(warehouse_id);",
    "CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date);",
    "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);",
    # Procurement
    "CREATE INDEX IF NOT EXISTS idx_procurement_product ON procurement(product_id);",
    "CREATE INDEX IF NOT EXISTS idx_procurement_supplier ON procurement(supplier_id);",
    "CREATE INDEX IF NOT EXISTS idx_procurement_date ON procurement(po_date);",
    "CREATE INDEX IF NOT EXISTS idx_procurement_status ON procurement(po_status);",
]


def create_indexes(engine: Engine) -> None:
    """
    Create all database indexes.

    Indexes are idempotent (IF NOT EXISTS) so this can run multiple times safely.

    Args:
        engine: SQLAlchemy Engine instance.
    """
    with engine.connect() as conn:
        for stmt in INDEX_DEFINITIONS:
            conn.execute(text(stmt))
        conn.commit()
    print(f"  ✓ {len(INDEX_DEFINITIONS)} indexes created/verified")


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

# Column → SQLite type overrides for correct dtype storage
DTYPE_OVERRIDES: dict[str, dict] = {
    "products": {
        "is_active": "BOOLEAN",
        "unit_cost_usd": "REAL",
        "unit_price_usd": "REAL",
        "gross_margin_pct": "REAL",
        "weight_kg": "REAL",
    },
    "suppliers": {
        "is_active": "BOOLEAN",
        "defect_rate_pct": "REAL",
        "on_time_delivery_pct": "REAL",
    },
    "warehouses": {
        "is_active": "BOOLEAN",
        "current_utilization_pct": "REAL",
        "operating_cost_usd_month": "INTEGER",
    },
    "inventory": {
        "inventory_value_usd": "REAL",
        "days_of_stock_remaining": "REAL",
    },
    "orders": {
        "unit_price_usd": "REAL",
        "total_value_usd": "REAL",
        "is_late_delivery": "BOOLEAN",
    },
    "procurement": {
        "unit_cost_usd": "REAL",
        "total_cost_usd": "REAL",
        "fill_rate_pct": "REAL",
        "is_on_time": "BOOLEAN",
    },
}


def load_dataframe(
    df: pd.DataFrame,
    table_name: str,
    engine: Engine,
    chunksize: int = 500,
) -> None:
    """
    Insert a DataFrame into SQLite using pandas.to_sql().

    Uses 'replace' to make this idempotent — running the pipeline twice
    will not create duplicate rows.

    Args:
        df: Cleaned DataFrame to insert.
        table_name: Target SQLite table name.
        engine: SQLAlchemy Engine instance.
        chunksize: Number of rows per INSERT batch (prevents memory spikes).
    """
    # Convert boolean columns to int for SQLite compatibility
    bool_cols = df.select_dtypes(include="bool").columns.tolist()
    if bool_cols:
        df = df.copy()
        df[bool_cols] = df[bool_cols].astype(int)

    # Convert Period columns to string (SQLite has no Period type)
    for col in df.columns:
        if hasattr(df[col], "dt") and hasattr(df[col].dt, "to_timestamp"):
            df[col] = df[col].astype(str)

    df.to_sql(
        name=table_name,
        con=engine,
        if_exists="replace",
        index=False,
        chunksize=chunksize,
    )
    print(f"  ✓ Table '{table_name}' → {len(df):,} rows loaded")


# ---------------------------------------------------------------------------
# Pipeline orchestrator
# ---------------------------------------------------------------------------

def load_all_tables(
    tables: dict[str, pd.DataFrame],
    engine: Engine,
) -> None:
    """
    Load all DataFrames into SQLite in dependency order.

    Load order matters: master tables first (no FK deps), then transactional.

    Args:
        tables: Dictionary of table_name → cleaned DataFrame.
        engine: SQLAlchemy Engine instance.
    """
    load_order = [
        "products",
        "suppliers",
        "warehouses",
        "inventory",
        "orders",
        "procurement",
    ]

    for table_name in load_order:
        if table_name in tables:
            load_dataframe(tables[table_name], table_name, engine)


def run_database_load(cleaned_data: dict[str, pd.DataFrame]) -> Engine:
    """
    Full database load: connect → load tables → create indexes.

    Args:
        cleaned_data: Output from etl.run_etl() or preprocess.run_preprocessing().

    Returns:
        The SQLAlchemy Engine (for use by analytics layer).
    """
    print("=" * 55)
    print("  Database Load — SQLite via SQLAlchemy")
    print("=" * 55)

    engine = get_engine()
    print(f"\nDatabase: {DATABASE_URL}")

    print("\nLoading tables...")
    load_all_tables(cleaned_data, engine)

    print("\nCreating indexes...")
    create_indexes(engine)

    print(f"\n✅ Database ready: database/inventory.db")
    return engine


# ---------------------------------------------------------------------------
# Utility: query helper
# ---------------------------------------------------------------------------

def run_query(sql: str, engine: Engine) -> pd.DataFrame:
    """
    Execute a SQL query and return results as a DataFrame.

    Args:
        sql: SQL query string.
        engine: SQLAlchemy Engine instance.

    Returns:
        Query results as a pandas DataFrame.
    """
    with engine.connect() as conn:
        return pd.read_sql_query(text(sql), conn)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    from src.etl import run_etl

    cleaned = run_etl()
    engine = run_database_load(cleaned)

    # Quick validation
    print("\n--- Row count validation ---")
    for table in ["products", "suppliers", "warehouses", "inventory", "orders", "procurement"]:
        result = run_query(f"SELECT COUNT(*) as cnt FROM {table}", engine)
        print(f"  {table:<15} → {result['cnt'].iloc[0]:,} rows")
