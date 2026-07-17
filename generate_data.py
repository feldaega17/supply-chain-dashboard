"""
generate_data.py
================
Generates a realistic synthetic FMCG supply chain dataset.

Produces 6 CSV files in data/raw/:
  - products.csv       (120 SKUs)
  - suppliers.csv      (20 suppliers)
  - warehouses.csv     (6 warehouses)
  - inventory.csv      (720 stock records: 120 products × 6 warehouses)
  - orders.csv         (5,000 sales order transactions)
  - procurement.csv    (2,000 purchase order records)

Design rationale:
  - Seed is fixed (RANDOM_SEED=42) → fully reproducible
  - Seasonal patterns baked into order volume (Q4 spike)
  - Lead times vary by supplier country (realistic sourcing)
  - Some products intentionally below reorder point (triggers alerts)
"""

import sys
from pathlib import Path

# Allow importing from src/ when run from project root
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
from faker import Faker

from src.config import (
    CATEGORY_SUBCATEGORIES,
    DATE_END,
    DATE_START,
    N_ORDERS,
    N_PROCUREMENT,
    N_PRODUCTS,
    N_SUPPLIERS,
    N_WAREHOUSES,
    ORDER_STATUSES,
    ORDER_STATUS_WEIGHTS,
    PROCESSED_DIR,
    PRODUCT_CATEGORIES,
    PROCUREMENT_CSV,
    RAW_DIR,
    RANDOM_SEED,
    SUPPLIER_COUNTRIES,
    WAREHOUSE_LOCATIONS,
    INVENTORY_CSV,
    ORDERS_CSV,
    PRODUCTS_CSV,
    SUPPLIERS_CSV,
    WAREHOUSES_CSV,
)

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
rng = np.random.default_rng(RANDOM_SEED)
fake = Faker()
Faker.seed(RANDOM_SEED)
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def random_dates(start: str, end: str, n: int) -> pd.Series:
    """Generate n random dates between start and end (uniform distribution)."""
    start_ts = pd.Timestamp(start).value
    end_ts = pd.Timestamp(end).value
    random_ts = rng.integers(start_ts, end_ts, n)
    return pd.Series(pd.to_datetime(random_ts))


def weighted_random_choice(choices: list, weights: list, n: int) -> np.ndarray:
    """Choose n items from choices with given probabilities."""
    probs = np.array(weights) / sum(weights)
    return rng.choice(choices, size=n, p=probs)


# ---------------------------------------------------------------------------
# 1. Suppliers
# ---------------------------------------------------------------------------

def generate_suppliers() -> pd.DataFrame:
    """
    Generate supplier master data.
    Lead time varies by country (China/India ~15 days, Germany/USA ~25 days).
    """
    # Country-to-lead-time-range mapping (realistic FMCG sourcing)
    lead_time_ranges = {
        "China": (10, 20),
        "India": (12, 22),
        "Germany": (20, 35),
        "USA": (18, 30),
        "Brazil": (25, 45),
        "Indonesia": (3, 10),
        "Vietnam": (12, 20),
        "Thailand": (10, 18),
        "Malaysia": (8, 15),
        "South Korea": (14, 25),
    }

    suppliers = []
    for i in range(1, N_SUPPLIERS + 1):
        country = rng.choice(SUPPLIER_COUNTRIES)
        lo, hi = lead_time_ranges[country]
        avg_lead = rng.integers(lo, hi)
        suppliers.append(
            {
                "supplier_id": f"SUP{i:03d}",
                "supplier_name": f"{fake.company()} {rng.choice(['Trading', 'Manufacturing', 'Industries', 'Corp', 'Ltd'])}",
                "country": country,
                "contact_name": fake.name(),
                "contact_email": fake.company_email(),
                "avg_lead_time_days": int(avg_lead),
                "defect_rate_pct": round(float(rng.uniform(0.5, 5.0)), 2),
                "on_time_delivery_pct": round(float(rng.uniform(70.0, 99.0)), 1),
                "payment_terms_days": int(rng.choice([30, 45, 60, 90])),
                "is_active": rng.choice([True, True, True, False]),  # 75% active
            }
        )

    df = pd.DataFrame(suppliers)
    df.to_csv(SUPPLIERS_CSV, index=False)
    print(f"  ✓ suppliers.csv  → {len(df):,} rows")
    return df


# ---------------------------------------------------------------------------
# 2. Warehouses
# ---------------------------------------------------------------------------

def generate_warehouses() -> pd.DataFrame:
    """Generate warehouse master data with capacity and utilization."""
    warehouses = []
    for i, loc in enumerate(WAREHOUSE_LOCATIONS, start=1):
        capacity = int(rng.integers(5_000, 20_000))
        utilization = round(float(rng.uniform(0.45, 0.92)), 2)
        warehouses.append(
            {
                "warehouse_id": f"WH{i:02d}",
                "warehouse_name": loc["name"],
                "city": loc["city"],
                "region": loc["region"],
                "capacity_units": capacity,
                "current_utilization_pct": utilization * 100,
                "manager_name": fake.name(),
                "operating_cost_usd_month": int(rng.integers(15_000, 80_000)),
                "is_active": True,
            }
        )

    df = pd.DataFrame(warehouses)
    df.to_csv(WAREHOUSES_CSV, index=False)
    print(f"  ✓ warehouses.csv → {len(df):,} rows")
    return df


# ---------------------------------------------------------------------------
# 3. Products
# ---------------------------------------------------------------------------

def generate_products() -> pd.DataFrame:
    """
    Generate product master data (SKUs).
    Pricing follows category-specific cost bands (e.g., Baby Care is premium).
    """
    cost_bands = {
        "Personal Care": (1.5, 8.0),
        "Home Care": (0.8, 5.0),
        "Food & Beverage": (0.5, 4.0),
        "Health & Nutrition": (5.0, 25.0),
        "Baby Care": (3.0, 15.0),
        "Pet Care": (2.0, 12.0),
    }

    products = []
    for i in range(1, N_PRODUCTS + 1):
        category = rng.choice(PRODUCT_CATEGORIES)
        subcategory = rng.choice(CATEGORY_SUBCATEGORIES[category])
        lo, hi = cost_bands[category]
        unit_cost = round(float(rng.uniform(lo, hi)), 2)
        # Margin between 25% and 60%
        margin = rng.uniform(0.25, 0.60)
        unit_price = round(unit_cost * (1 + margin), 2)
        reorder_point = int(rng.integers(50, 300))
        safety_stock = int(reorder_point * rng.uniform(0.2, 0.5))

        products.append(
            {
                "product_id": f"SKU{i:04d}",
                "product_name": f"{subcategory} {fake.color_name()} {rng.integers(100, 999)}ml",
                "category": category,
                "subcategory": subcategory,
                "brand": rng.choice(["BrandA", "BrandB", "BrandC", "BrandD", "BrandE"]),
                "sku": f"SKU{i:04d}",
                "unit_cost_usd": unit_cost,
                "unit_price_usd": unit_price,
                "unit_of_measure": rng.choice(["Each", "Pack", "Box", "Case"]),
                "weight_kg": round(float(rng.uniform(0.1, 5.0)), 2),
                "reorder_point": reorder_point,
                "safety_stock": safety_stock,
                "is_active": rng.choice([True, True, True, True, False]),  # 80% active
            }
        )

    df = pd.DataFrame(products)
    df.to_csv(PRODUCTS_CSV, index=False)
    print(f"  ✓ products.csv   → {len(df):,} rows")
    return df


# ---------------------------------------------------------------------------
# 4. Inventory
# ---------------------------------------------------------------------------

def generate_inventory(
    products: pd.DataFrame,
    warehouses: pd.DataFrame,
) -> pd.DataFrame:
    """
    Generate inventory snapshots: one row per (product, warehouse) combination.
    Intentionally creates ~15% of products below reorder_point to trigger alerts.
    """
    records = []
    record_id = 1
    dates = random_dates(DATE_START, DATE_END, len(products) * len(warehouses))
    idx = 0

    for _, prod in products.iterrows():
        for _, wh in warehouses.iterrows():
            reorder_pt = prod["reorder_point"]

            # 15% chance stock falls below reorder point (realistic stockout scenario)
            if rng.random() < 0.15:
                stock_qty = int(rng.integers(0, reorder_pt))
            else:
                stock_qty = int(rng.integers(reorder_pt, reorder_pt * 4))

            records.append(
                {
                    "inventory_id": f"INV{record_id:06d}",
                    "product_id": prod["product_id"],
                    "warehouse_id": wh["warehouse_id"],
                    "stock_quantity": stock_qty,
                    "reserved_quantity": int(rng.integers(0, max(1, stock_qty // 5))),
                    "last_restock_date": dates[idx].strftime("%Y-%m-%d"),
                    "last_updated": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
            record_id += 1
            idx += 1

    df = pd.DataFrame(records)
    df.to_csv(INVENTORY_CSV, index=False)
    print(f"  ✓ inventory.csv  → {len(df):,} rows")
    return df


# ---------------------------------------------------------------------------
# 5. Orders
# ---------------------------------------------------------------------------

def generate_orders(
    products: pd.DataFrame,
    suppliers: pd.DataFrame,
    warehouses: pd.DataFrame,
) -> pd.DataFrame:
    """
    Generate sales order transactions.
    Q4 has ~40% higher volume (holiday season effect — realistic FMCG pattern).
    """
    active_products = products[products["is_active"]]["product_id"].tolist()
    active_suppliers = suppliers[suppliers["is_active"]]["supplier_id"].tolist()
    warehouse_ids = warehouses["warehouse_id"].tolist()

    all_dates = random_dates(DATE_START, DATE_END, N_ORDERS * 3)

    # Apply Q4 seasonality: keep more Q4 dates
    q4_mask = all_dates.dt.month.isin([10, 11, 12])
    q4_dates = all_dates[q4_mask]
    non_q4_dates = all_dates[~q4_mask]
    # Compose: 40% Q4, 60% rest
    n_q4 = int(N_ORDERS * 0.40)
    n_non_q4 = N_ORDERS - n_q4
    q4_sample = q4_dates[: min(n_q4, len(q4_dates))]
    non_q4_sample = non_q4_dates[: min(n_non_q4, len(non_q4_dates))]
    order_dates = pd.concat(
        [pd.Series(q4_sample), pd.Series(non_q4_sample)]
    ).sample(frac=1, random_state=RANDOM_SEED).reset_index(drop=True)
    order_dates = order_dates[:N_ORDERS]

    customer_regions = ["Java", "Sumatra", "Kalimantan", "Sulawesi", "Papua", "Bali", "NTT"]

    records = []
    for i in range(N_ORDERS):
        prod_id = rng.choice(active_products)
        prod_row = products[products["product_id"] == prod_id].iloc[0]
        qty = int(rng.integers(1, 200))
        unit_price = float(prod_row["unit_price_usd"])
        status = weighted_random_choice(ORDER_STATUSES, ORDER_STATUS_WEIGHTS, 1)[0]
        order_date = order_dates.iloc[i]
        # Delivery 1–15 days after order
        delivery_days = int(rng.integers(1, 15))
        delivery_date = order_date + pd.Timedelta(days=delivery_days)

        records.append(
            {
                "order_id": f"ORD{i + 1:06d}",
                "product_id": prod_id,
                "supplier_id": rng.choice(active_suppliers),
                "warehouse_id": rng.choice(warehouse_ids),
                "order_date": order_date.strftime("%Y-%m-%d"),
                "delivery_date": delivery_date.strftime("%Y-%m-%d"),
                "quantity": qty,
                "unit_price_usd": unit_price,
                "total_value_usd": round(qty * unit_price, 2),
                "status": status,
                "customer_region": rng.choice(customer_regions),
                "shipping_mode": rng.choice(["Sea", "Air", "Road", "Rail"]),
            }
        )

    df = pd.DataFrame(records)
    df.to_csv(ORDERS_CSV, index=False)
    print(f"  ✓ orders.csv     → {len(df):,} rows")
    return df


# ---------------------------------------------------------------------------
# 6. Procurement
# ---------------------------------------------------------------------------

def generate_procurement(
    products: pd.DataFrame,
    suppliers: pd.DataFrame,
    warehouses: pd.DataFrame,
) -> pd.DataFrame:
    """
    Generate purchase order records.
    Actual lead time is jittered around supplier's avg_lead_time to show variance.
    """
    active_products = products[products["is_active"]]["product_id"].tolist()
    active_suppliers = suppliers[suppliers["is_active"]]["supplier_id"].tolist()
    po_dates = random_dates(DATE_START, DATE_END, N_PROCUREMENT)

    records = []
    for i in range(N_PROCUREMENT):
        prod_id = rng.choice(active_products)
        sup_id = rng.choice(active_suppliers)
        prod_row = products[products["product_id"] == prod_id].iloc[0]
        sup_row = suppliers[suppliers["supplier_id"] == sup_id].iloc[0]

        qty = int(rng.integers(50, 2000))
        unit_cost = float(prod_row["unit_cost_usd"])
        avg_lead = int(sup_row["avg_lead_time_days"])
        # Actual lead time: avg ± 30% jitter
        actual_lead = max(1, int(avg_lead + rng.integers(-avg_lead // 3, avg_lead // 3 + 1)))
        po_date = po_dates.iloc[i]
        delivery_date = po_date + pd.Timedelta(days=actual_lead)

        records.append(
            {
                "po_id": f"PO{i + 1:06d}",
                "product_id": prod_id,
                "supplier_id": sup_id,
                "warehouse_id": rng.choice(warehouses["warehouse_id"].tolist()),
                "po_date": po_date.strftime("%Y-%m-%d"),
                "expected_delivery_date": delivery_date.strftime("%Y-%m-%d"),
                "actual_delivery_date": (
                    delivery_date + pd.Timedelta(days=int(rng.integers(-3, 8)))
                ).strftime("%Y-%m-%d"),
                "quantity_ordered": qty,
                "quantity_received": int(qty * rng.uniform(0.85, 1.0)),
                "unit_cost_usd": unit_cost,
                "total_cost_usd": round(qty * unit_cost, 2),
                "po_status": rng.choice(
                    ["Received", "Received", "Received", "Partial", "Pending", "Cancelled"],
                ),
                "lead_time_days": actual_lead,
            }
        )

    df = pd.DataFrame(records)
    df.to_csv(PROCUREMENT_CSV, index=False)
    print(f"  ✓ procurement.csv → {len(df):,} rows")
    return df


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    """Orchestrate data generation in dependency order."""
    print("=" * 55)
    print("  FMCG Supply Chain Data Generator")
    print("=" * 55)
    print("\nGenerating master data...")
    suppliers = generate_suppliers()
    warehouses = generate_warehouses()
    products = generate_products()

    print("\nGenerating transactional data...")
    generate_inventory(products, warehouses)
    generate_orders(products, suppliers, warehouses)
    generate_procurement(products, suppliers, warehouses)

    print(f"\n✅ All CSV files written to: {RAW_DIR}")
    print("   Run `python src/etl.py` next to clean and transform the data.")


if __name__ == "__main__":
    main()
