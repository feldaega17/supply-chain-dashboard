"""
preprocess.py
=============
Domain-specific preprocessing layer that sits between ETL and analytics.

This module computes business-level metrics that require cross-table joins
and are too complex for the ETL pipeline alone:

  - days_of_stock_remaining   (inventory / avg daily demand)
  - inventory_turnover        (demand / avg inventory)
  - supplier_scorecard        (composite score: on-time, defect, lead time)
  - demand_forecast_proxy     (trailing 30-day rolling average)

Design note:
  ETL handles data quality → Preprocess handles business logic.
  This separation keeps each layer single-responsibility and testable.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from src.config import (
    PROCESSED_INVENTORY,
    PROCESSED_ORDERS,
    PROCESSED_PROCUREMENT,
    PROCESSED_PRODUCTS,
    PROCESSED_SUPPLIERS,
)


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------

def load_cleaned_data() -> dict[str, pd.DataFrame]:
    """Load all processed CSVs into a dict of DataFrames."""
    date_cols = {
        "orders": ["order_date", "delivery_date"],
        "procurement": ["po_date", "expected_delivery_date", "actual_delivery_date"],
        "inventory": ["last_restock_date", "last_updated"],
    }

    tables = {
        "products": PROCESSED_PRODUCTS,
        "suppliers": PROCESSED_SUPPLIERS,
        "inventory": PROCESSED_INVENTORY,
        "orders": PROCESSED_ORDERS,
        "procurement": PROCESSED_PROCUREMENT,
    }

    data: dict[str, pd.DataFrame] = {}
    for name, path in tables.items():
        df = pd.read_csv(path)
        if name in date_cols:
            for col in date_cols[name]:
                if col in df.columns:
                    df[col] = pd.to_datetime(df[col], errors="coerce")
        data[name] = df

    return data


# ---------------------------------------------------------------------------
# Business metric computations
# ---------------------------------------------------------------------------

def compute_avg_daily_demand(orders: pd.DataFrame) -> pd.DataFrame:
    """
    Compute average daily demand per product from order history.

    Logic:
      avg_daily_demand = total_quantity_delivered / date_range_days

    Args:
        orders: Cleaned orders DataFrame.

    Returns:
        DataFrame with columns [product_id, avg_daily_demand].
    """
    delivered = orders[orders["status"] == "Delivered"].copy()

    # Total demand per product
    total_demand = (
        delivered.groupby("product_id")["quantity"]
        .sum()
        .reset_index(name="total_quantity")
    )

    # Date range of the dataset
    date_range_days = (
        (orders["order_date"].max() - orders["order_date"].min()).days or 1
    )

    total_demand["avg_daily_demand"] = (
        total_demand["total_quantity"] / date_range_days
    ).round(4)

    return total_demand[["product_id", "avg_daily_demand"]]


def compute_days_of_stock(
    inventory: pd.DataFrame,
    avg_daily_demand: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute days of stock remaining for each inventory record.

    days_of_stock = available_quantity / avg_daily_demand
    Capped at 365 days to prevent infinite values for slow-movers.

    Args:
        inventory: Cleaned inventory DataFrame.
        avg_daily_demand: Output of compute_avg_daily_demand().

    Returns:
        Inventory DataFrame with 'days_of_stock_remaining' column added.
    """
    df = inventory.merge(avg_daily_demand, on="product_id", how="left")
    df["avg_daily_demand"] = df["avg_daily_demand"].fillna(0.001)  # avoid division by zero

    df["days_of_stock_remaining"] = (
        df["available_quantity"] / df["avg_daily_demand"]
    ).clip(upper=365).round(1)

    return df


def compute_inventory_turnover(
    inventory: pd.DataFrame,
    orders: pd.DataFrame,
    products: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute inventory turnover ratio per product.

    Inventory Turnover = COGS / Average Inventory Value
      COGS ≈ units_sold × unit_cost
      Avg Inventory Value = avg(stock_quantity) × unit_cost

    Higher turnover = faster-selling product (good for FMCG).

    Returns:
        DataFrame with [product_id, inventory_turnover].
    """
    # COGS per product
    delivered = orders[orders["status"] == "Delivered"].copy()
    prod_cost = products[["product_id", "unit_cost_usd"]]
    delivered = delivered.merge(prod_cost, on="product_id", how="left")
    delivered["cogs"] = delivered["quantity"] * delivered["unit_cost_usd"]
    cogs = delivered.groupby("product_id")["cogs"].sum().reset_index()

    # Average inventory value per product
    avg_inv = (
        inventory.merge(prod_cost, on="product_id", how="left")
        .assign(inv_value=lambda x: x["stock_quantity"] * x["unit_cost_usd"])
        .groupby("product_id")["inv_value"]
        .mean()
        .reset_index(name="avg_inventory_value")
    )

    turnover_df = cogs.merge(avg_inv, on="product_id", how="left")
    turnover_df["avg_inventory_value"] = turnover_df["avg_inventory_value"].replace(0, np.nan)
    turnover_df["inventory_turnover"] = (
        turnover_df["cogs"] / turnover_df["avg_inventory_value"]
    ).round(2)

    return turnover_df[["product_id", "inventory_turnover"]]


def compute_supplier_scorecard(
    suppliers: pd.DataFrame,
    procurement: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute a composite supplier performance score (0–100).

    Score components:
      - On-time delivery rate (40% weight)
      - Defect rate inverted (30% weight): (1 - defect_rate/100) × 100
      - Lead time score (30% weight): shorter lead time = higher score

    Args:
        suppliers: Cleaned suppliers DataFrame.
        procurement: Cleaned procurement DataFrame.

    Returns:
        Supplier DataFrame with 'composite_score' and 'scorecard_rank' added.
    """
    # Actual on-time delivery rate from procurement records
    po_ontime = (
        procurement.groupby("supplier_id")["is_on_time"]
        .mean()
        .mul(100)
        .round(1)
        .reset_index(name="actual_ontime_pct")
    )

    # Actual average lead time from procurement records
    po_lead = (
        procurement.groupby("supplier_id")["actual_lead_time_days"]
        .mean()
        .round(1)
        .reset_index(name="actual_avg_lead_time")
    )

    # Actual fill rate from procurement records
    po_fill = (
        procurement.groupby("supplier_id")["fill_rate_pct"]
        .mean()
        .round(1)
        .reset_index(name="actual_fill_rate_pct")
    )

    df = (
        suppliers
        .merge(po_ontime, on="supplier_id", how="left")
        .merge(po_lead, on="supplier_id", how="left")
        .merge(po_fill, on="supplier_id", how="left")
    )

    # Fill missing with supplier master data
    df["actual_ontime_pct"] = df["actual_ontime_pct"].fillna(df["on_time_delivery_pct"])
    df["actual_avg_lead_time"] = df["actual_avg_lead_time"].fillna(df["avg_lead_time_days"])
    df["actual_fill_rate_pct"] = df["actual_fill_rate_pct"].fillna(90.0)

    # Composite score components (all normalized to [0, 100])
    max_lead = df["actual_avg_lead_time"].max()
    df["lead_time_score"] = (
        (1 - df["actual_avg_lead_time"] / max_lead) * 100
    ).clip(0, 100)

    df["defect_score"] = (1 - df["defect_rate_pct"] / 100) * 100

    # Weighted composite (weights sum to 1)
    df["composite_score"] = (
        df["actual_ontime_pct"] * 0.40
        + df["defect_score"] * 0.30
        + df["lead_time_score"] * 0.30
    ).round(1)

    df["scorecard_rank"] = df["composite_score"].rank(ascending=False).astype(int)

    return df


def compute_monthly_kpis(
    orders: pd.DataFrame,
    procurement: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute monthly aggregated KPIs for trend analysis.

    Returns:
        DataFrame with [year_month, total_orders, total_order_value,
                        total_procurement_cost, avg_lead_time].
    """
    # Monthly orders
    orders_monthly = (
        orders.dropna(subset=["order_date"])
        .assign(year_month=lambda x: x["order_date"].dt.to_period("M"))
        .groupby("year_month")
        .agg(
            total_orders=("order_id", "count"),
            total_order_value=("total_value_usd", "sum"),
        )
        .reset_index()
    )

    # Monthly procurement
    proc_monthly = (
        procurement.dropna(subset=["po_date"])
        .assign(year_month=lambda x: x["po_date"].dt.to_period("M"))
        .groupby("year_month")
        .agg(
            total_procurement_cost=("total_cost_usd", "sum"),
            avg_lead_time=("actual_lead_time_days", "mean"),
            total_pos=("po_id", "count"),
        )
        .reset_index()
    )
    proc_monthly["avg_lead_time"] = proc_monthly["avg_lead_time"].round(1)

    # Merge
    monthly = orders_monthly.merge(proc_monthly, on="year_month", how="outer")
    monthly["year_month"] = monthly["year_month"].astype(str)
    monthly = monthly.sort_values("year_month")

    return monthly


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def run_preprocessing() -> dict[str, pd.DataFrame]:
    """
    Execute all preprocessing computations.

    Returns:
        Dictionary of enriched DataFrames ready for the analytics layer.
    """
    print("=" * 55)
    print("  Preprocessing — Business Metric Computation")
    print("=" * 55)

    data = load_cleaned_data()
    orders = data["orders"]
    procurement = data["procurement"]
    inventory = data["inventory"]
    products = data["products"]
    suppliers = data["suppliers"]

    print("\nComputing avg daily demand...")
    avg_demand = compute_avg_daily_demand(orders)

    print("Computing days of stock remaining...")
    inventory_enriched = compute_days_of_stock(inventory, avg_demand)

    print("Computing inventory turnover...")
    turnover = compute_inventory_turnover(inventory, orders, products)

    print("Computing supplier scorecard...")
    supplier_scorecard = compute_supplier_scorecard(suppliers, procurement)

    print("Computing monthly KPIs...")
    monthly_kpis = compute_monthly_kpis(orders, procurement)

    print(f"\n✅ Preprocessing complete")
    print(f"   Inventory enriched: {len(inventory_enriched):,} rows")
    print(f"   Supplier scorecards: {len(supplier_scorecard):,} suppliers")
    print(f"   Monthly KPI periods: {len(monthly_kpis):,} months")

    return {
        "avg_demand": avg_demand,
        "inventory_enriched": inventory_enriched,
        "turnover": turnover,
        "supplier_scorecard": supplier_scorecard,
        "monthly_kpis": monthly_kpis,
        **data,  # pass through base cleaned tables
    }


if __name__ == "__main__":
    run_preprocessing()
