"""
etl.py
======
ETL (Extract → Transform → Load) pipeline for the Supply Chain Dashboard.

Pipeline stages:
  1. Extract   — Load raw CSVs with schema validation
  2. Transform — Clean, standardize, and enrich the data
  3. Load      — Save cleaned DataFrames to data/processed/

Design decisions:
  - Each table has its own extractor + transformer function → easy to maintain
  - All transformations are logged with before/after row counts
  - No data is silently dropped — all removals are logged
  - Calculated columns added here (not in the DB) → portable analytics
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from src.config import (
    CRITICAL_STOCK_MULTIPLIER,
    INVENTORY_CSV,
    LOW_STOCK_MULTIPLIER,
    ORDERS_CSV,
    OVERSTOCK_MULTIPLIER,
    PROCUREMENT_CSV,
    PROCESSED_INVENTORY,
    PROCESSED_ORDERS,
    PROCESSED_PROCUREMENT,
    PROCESSED_PRODUCTS,
    PROCESSED_SUPPLIERS,
    PROCESSED_WAREHOUSES,
    PRODUCTS_CSV,
    SUPPLIERS_CSV,
    WAREHOUSES_CSV,
)


# ---------------------------------------------------------------------------
# EXTRACT
# ---------------------------------------------------------------------------

def extract_csv(path: Path, name: str) -> pd.DataFrame:
    """
    Load a CSV file with basic existence and emptiness checks.

    Args:
        path: Absolute path to the CSV file.
        name: Human-readable table name for logging.

    Returns:
        Raw DataFrame.

    Raises:
        FileNotFoundError: If the CSV file does not exist.
        ValueError: If the CSV is empty after loading.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"[ETL] Raw file not found: {path}\n"
            "Run `python generate_data.py` first."
        )

    df = pd.read_csv(path)

    if df.empty:
        raise ValueError(f"[ETL] {name} CSV is empty: {path}")

    print(f"  [EXTRACT] {name:<20} → {len(df):>6,} rows | {len(df.columns)} columns")
    return df


# ---------------------------------------------------------------------------
# TRANSFORM — shared utilities
# ---------------------------------------------------------------------------

def _drop_duplicates(df: pd.DataFrame, subset: list[str], name: str) -> pd.DataFrame:
    """Remove duplicate rows and log the count removed."""
    before = len(df)
    df = df.drop_duplicates(subset=subset, keep="first")
    removed = before - len(df)
    if removed:
        print(f"    [DEDUP] {name}: removed {removed} duplicate rows")
    return df


def _parse_dates(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Convert string date columns to datetime64, coercing errors to NaT."""
    for col in columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    return df


def _standardize_text(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Strip whitespace and apply Title Case to string columns."""
    for col in columns:
        if col in df.columns and df[col].dtype == object:
            df[col] = df[col].str.strip().str.title()
    return df


def _fill_numeric_nulls(df: pd.DataFrame, columns: list[str], fill_value: float = 0.0) -> pd.DataFrame:
    """Fill NaN in numeric columns with a sensible default."""
    for col in columns:
        if col in df.columns:
            null_count = df[col].isna().sum()
            if null_count:
                print(f"    [FILL] '{col}': filled {null_count} nulls with {fill_value}")
            df[col] = df[col].fillna(fill_value)
    return df


def _clip_negatives(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Clip negative values to 0 in numeric columns (e.g., negative stock)."""
    for col in columns:
        if col in df.columns:
            neg_count = (df[col] < 0).sum()
            if neg_count:
                print(f"    [CLIP] '{col}': clipped {neg_count} negative values to 0")
            df[col] = df[col].clip(lower=0)
    return df


# ---------------------------------------------------------------------------
# TRANSFORM — per-table transformers
# ---------------------------------------------------------------------------

def transform_suppliers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean and enrich supplier data.

    Transformations:
      - Standardize text fields
      - Fill missing numeric fields
      - Clip invalid percentages to [0, 100]
      - Derive 'performance_tier' from on_time_delivery_pct
    """
    df = _drop_duplicates(df, ["supplier_id"], "suppliers")
    df = _standardize_text(df, ["supplier_name", "country", "contact_name"])
    df = _fill_numeric_nulls(df, ["avg_lead_time_days", "defect_rate_pct", "on_time_delivery_pct"])
    df = _clip_negatives(df, ["avg_lead_time_days", "defect_rate_pct"])

    # Clip percentages to valid range
    df["defect_rate_pct"] = df["defect_rate_pct"].clip(0, 100)
    df["on_time_delivery_pct"] = df["on_time_delivery_pct"].clip(0, 100)

    # Derived column: performance tier based on on-time delivery
    df["performance_tier"] = pd.cut(
        df["on_time_delivery_pct"],
        bins=[0, 75, 85, 95, 100],
        labels=["Poor", "Fair", "Good", "Excellent"],
        right=True,
    ).astype(str)

    return df


def transform_warehouses(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean warehouse data and derive utilization status.

    Transformations:
      - Standardize text
      - Clip utilization to [0, 100]
      - Derive 'utilization_status': Low / Moderate / High / Critical
    """
    df = _drop_duplicates(df, ["warehouse_id"], "warehouses")
    df = _standardize_text(df, ["warehouse_name", "city", "region"])
    df = _fill_numeric_nulls(df, ["capacity_units", "current_utilization_pct", "operating_cost_usd_month"])
    df["current_utilization_pct"] = df["current_utilization_pct"].clip(0, 100)

    df["utilization_status"] = pd.cut(
        df["current_utilization_pct"],
        bins=[0, 50, 70, 85, 100],
        labels=["Low", "Moderate", "High", "Critical"],
        right=True,
    ).astype(str)

    # Derived: used_capacity_units
    df["used_capacity_units"] = (
        df["capacity_units"] * df["current_utilization_pct"] / 100
    ).round(0).astype(int)

    return df


def transform_products(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean product master data.

    Transformations:
      - Standardize category/subcategory text
      - Clip negative costs to 0
      - Ensure unit_price > unit_cost (flip if violated)
      - Derive 'gross_margin_pct'
    """
    df = _drop_duplicates(df, ["product_id"], "products")
    df = _standardize_text(df, ["category", "subcategory", "brand", "unit_of_measure"])
    df = _fill_numeric_nulls(df, ["unit_cost_usd", "unit_price_usd", "reorder_point", "safety_stock", "weight_kg"])
    df = _clip_negatives(df, ["unit_cost_usd", "unit_price_usd", "reorder_point", "safety_stock", "weight_kg"])

    # Fix inverted prices (unit_price must be >= unit_cost)
    inverted = df["unit_price_usd"] < df["unit_cost_usd"]
    if inverted.any():
        print(f"    [FIX] {inverted.sum()} products had price < cost → swapped")
        df.loc[inverted, ["unit_cost_usd", "unit_price_usd"]] = (
            df.loc[inverted, ["unit_price_usd", "unit_cost_usd"]].values
        )

    # Derived: gross margin percentage
    df["gross_margin_pct"] = (
        (df["unit_price_usd"] - df["unit_cost_usd"]) / df["unit_price_usd"] * 100
    ).round(2)

    return df


def transform_inventory(
    df: pd.DataFrame,
    products: pd.DataFrame,
) -> pd.DataFrame:
    """
    Clean inventory snapshots and derive stock status KPIs.

    Transformations:
      - Parse dates
      - Clip negative quantities
      - Join reorder_point from products
      - Derive 'stock_status': Critical / Low / Normal / Overstock
      - Derive 'inventory_value_usd': stock_quantity × unit_cost_usd
      - Derive 'available_quantity': stock - reserved
    """
    df = _drop_duplicates(df, ["inventory_id"], "inventory")
    df = _parse_dates(df, ["last_restock_date", "last_updated"])
    df = _fill_numeric_nulls(df, ["stock_quantity", "reserved_quantity"])
    df = _clip_negatives(df, ["stock_quantity", "reserved_quantity"])

    # Ensure reserved ≤ stock
    over_reserved = df["reserved_quantity"] > df["stock_quantity"]
    df.loc[over_reserved, "reserved_quantity"] = df.loc[over_reserved, "stock_quantity"]

    # Join product attributes needed for derived columns
    prod_attrs = products[["product_id", "reorder_point", "unit_cost_usd"]].copy()
    df = df.merge(prod_attrs, on="product_id", how="left")

    # Derived: available quantity
    df["available_quantity"] = (df["stock_quantity"] - df["reserved_quantity"]).clip(lower=0)

    # Derived: inventory value
    df["inventory_value_usd"] = (df["stock_quantity"] * df["unit_cost_usd"]).round(2)

    # Derived: stock status based on thresholds
    conditions = [
        df["stock_quantity"] < df["reorder_point"] * CRITICAL_STOCK_MULTIPLIER,
        df["stock_quantity"] < df["reorder_point"] * LOW_STOCK_MULTIPLIER,
        df["stock_quantity"] > df["reorder_point"] * OVERSTOCK_MULTIPLIER,
    ]
    choices = ["Critical", "Low", "Overstock"]
    df["stock_status"] = np.select(conditions, choices, default="Normal")

    # Clean up joined columns (keep reorder_point for reference)
    df = df.drop(columns=["unit_cost_usd"])

    return df


def transform_orders(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean sales order transactions.

    Transformations:
      - Parse dates
      - Standardize status text
      - Clip negative values
      - Derive 'delivery_days'
      - Derive 'is_late_delivery'
      - Extract 'order_month', 'order_year', 'order_quarter'
    """
    df = _drop_duplicates(df, ["order_id"], "orders")
    df = _parse_dates(df, ["order_date", "delivery_date"])
    df = _standardize_text(df, ["status", "customer_region", "shipping_mode"])
    df = _fill_numeric_nulls(df, ["quantity", "unit_price_usd", "total_value_usd"])
    df = _clip_negatives(df, ["quantity", "unit_price_usd", "total_value_usd"])

    # Drop rows with invalid order_date (can't do time-series without it)
    null_dates = df["order_date"].isna().sum()
    if null_dates:
        print(f"    [DROP] orders: dropped {null_dates} rows with null order_date")
        df = df.dropna(subset=["order_date"])

    # Recalculate total_value from quantity × unit_price (ensures consistency)
    df["total_value_usd"] = (df["quantity"] * df["unit_price_usd"]).round(2)

    # Derived: delivery time
    df["delivery_days"] = (df["delivery_date"] - df["order_date"]).dt.days.clip(lower=0)

    # Derived: late delivery flag (>7 days considered late for FMCG)
    df["is_late_delivery"] = df["delivery_days"] > 7

    # Derived: time dimensions for aggregation
    df["order_month"] = df["order_date"].dt.month
    df["order_year"] = df["order_date"].dt.year
    df["order_quarter"] = df["order_date"].dt.quarter

    return df


def transform_procurement(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean purchase order records.

    Transformations:
      - Parse dates
      - Clip negatives
      - Derive 'actual_lead_time_days'
      - Derive 'on_time' flag
      - Derive 'fill_rate_pct' (qty_received / qty_ordered)
      - Extract time dimensions
    """
    df = _drop_duplicates(df, ["po_id"], "procurement")
    df = _parse_dates(df, ["po_date", "expected_delivery_date", "actual_delivery_date"])
    df = _standardize_text(df, ["po_status"])
    df = _fill_numeric_nulls(
        df,
        ["quantity_ordered", "quantity_received", "unit_cost_usd", "total_cost_usd", "lead_time_days"],
    )
    df = _clip_negatives(
        df,
        ["quantity_ordered", "quantity_received", "unit_cost_usd", "total_cost_usd", "lead_time_days"],
    )

    # Drop rows with null po_date
    null_dates = df["po_date"].isna().sum()
    if null_dates:
        print(f"    [DROP] procurement: dropped {null_dates} rows with null po_date")
        df = df.dropna(subset=["po_date"])

    # Recalculate total_cost for consistency
    df["total_cost_usd"] = (df["quantity_ordered"] * df["unit_cost_usd"]).round(2)

    # Derived: actual lead time from PO date to actual delivery
    df["actual_lead_time_days"] = (
        df["actual_delivery_date"] - df["po_date"]
    ).dt.days.clip(lower=0)

    # Derived: on-time flag (actual ≤ expected)
    df["is_on_time"] = df["actual_delivery_date"] <= df["expected_delivery_date"]

    # Derived: fill rate (% of ordered quantity received)
    df["fill_rate_pct"] = (
        df["quantity_received"] / df["quantity_ordered"].replace(0, np.nan) * 100
    ).clip(0, 100).round(2)

    # Derived: time dimensions
    df["po_month"] = df["po_date"].dt.month
    df["po_year"] = df["po_date"].dt.year
    df["po_quarter"] = df["po_date"].dt.quarter

    return df


# ---------------------------------------------------------------------------
# LOAD
# ---------------------------------------------------------------------------

def save_processed(df: pd.DataFrame, path: Path, name: str) -> None:
    """Save a cleaned DataFrame to the processed directory as CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    print(f"  [SAVE] {name:<20} → {len(df):>6,} rows → {path.name}")


# ---------------------------------------------------------------------------
# PIPELINE ORCHESTRATOR
# ---------------------------------------------------------------------------

def run_etl() -> dict[str, pd.DataFrame]:
    """
    Execute the full ETL pipeline.

    Returns:
        Dictionary of cleaned DataFrames keyed by table name.
    """
    print("=" * 55)
    print("  ETL Pipeline — Supply Chain Analytics")
    print("=" * 55)

    # ── EXTRACT ────────────────────────────────────────────
    print("\n[1/3] Extracting raw data...")
    raw = {
        "suppliers": extract_csv(SUPPLIERS_CSV, "suppliers"),
        "warehouses": extract_csv(WAREHOUSES_CSV, "warehouses"),
        "products": extract_csv(PRODUCTS_CSV, "products"),
        "inventory": extract_csv(INVENTORY_CSV, "inventory"),
        "orders": extract_csv(ORDERS_CSV, "orders"),
        "procurement": extract_csv(PROCUREMENT_CSV, "procurement"),
    }

    # ── TRANSFORM ──────────────────────────────────────────
    print("\n[2/3] Transforming data...")
    cleaned = {}
    cleaned["suppliers"] = transform_suppliers(raw["suppliers"])
    cleaned["warehouses"] = transform_warehouses(raw["warehouses"])
    cleaned["products"] = transform_products(raw["products"])
    cleaned["inventory"] = transform_inventory(raw["inventory"], cleaned["products"])
    cleaned["orders"] = transform_orders(raw["orders"])
    cleaned["procurement"] = transform_procurement(raw["procurement"])

    # ── LOAD ───────────────────────────────────────────────
    print("\n[3/3] Saving cleaned data...")
    save_processed(cleaned["suppliers"], PROCESSED_SUPPLIERS, "suppliers_clean")
    save_processed(cleaned["warehouses"], PROCESSED_WAREHOUSES, "warehouses_clean")
    save_processed(cleaned["products"], PROCESSED_PRODUCTS, "products_clean")
    save_processed(cleaned["inventory"], PROCESSED_INVENTORY, "inventory_clean")
    save_processed(cleaned["orders"], PROCESSED_ORDERS, "orders_clean")
    save_processed(cleaned["procurement"], PROCESSED_PROCUREMENT, "procurement_clean")

    # ── SUMMARY ────────────────────────────────────────────
    total_rows = sum(len(df) for df in cleaned.values())
    print(f"\n✅ ETL complete — {total_rows:,} total rows across {len(cleaned)} tables")
    print(f"   Processed files saved to: data/processed/")

    return cleaned


if __name__ == "__main__":
    run_etl()
