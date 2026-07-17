"""
analytics.py
============
Analytics engine — all KPI computations and business insight generation.

This module is the single source of truth for dashboard metrics.
All functions:
  - Accept a SQLAlchemy Engine and optional filter parameters
  - Return typed DataFrames or scalar values
  - Never modify data — read-only operations only
  - Are independently callable (no hidden state)

Query strategy:
  - Simple aggregations → SQL queries (fast, leverages indexes)
  - Complex multi-step logic → Pandas (more readable, easier to test)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from typing import Optional
import pandas as pd
from sqlalchemy import Engine

from src.database import get_engine, run_query


# ---------------------------------------------------------------------------
# KPI: Top-level summary metrics
# ---------------------------------------------------------------------------

def get_kpi_summary(engine: Engine) -> dict[str, float | int]:
    """
    Compute all 10 top-level KPI cards for the Overview page.

    Returns:
        Dictionary of KPI name → scalar value.
    """
    kpis: dict[str, float | int] = {}

    # Total active products
    r = run_query("SELECT COUNT(*) as cnt FROM products WHERE is_active = 1", engine)
    kpis["total_products"] = int(r["cnt"].iloc[0])

    # Total inventory units (across all warehouses)
    r = run_query("SELECT COALESCE(SUM(stock_quantity), 0) as total FROM inventory", engine)
    kpis["total_inventory_units"] = int(r["total"].iloc[0])

    # Total inventory value (USD)
    r = run_query("SELECT COALESCE(SUM(inventory_value_usd), 0) as val FROM inventory", engine)
    kpis["total_inventory_value_usd"] = round(float(r["val"].iloc[0]), 2)

    # Total procurement cost (YTD — all time since it's simulated)
    r = run_query("SELECT COALESCE(SUM(total_cost_usd), 0) as cost FROM procurement", engine)
    kpis["total_procurement_cost_usd"] = round(float(r["cost"].iloc[0]), 2)

    # Total orders (delivered only)
    r = run_query("SELECT COUNT(*) as cnt FROM orders WHERE status = 'Delivered'", engine)
    kpis["total_delivered_orders"] = int(r["cnt"].iloc[0])

    # Average lead time (procurement actual)
    r = run_query(
        "SELECT ROUND(AVG(actual_lead_time_days), 1) as avg_lt FROM procurement WHERE actual_lead_time_days > 0",
        engine,
    )
    kpis["avg_lead_time_days"] = float(r["avg_lt"].iloc[0] or 0)

    # Active supplier count
    r = run_query("SELECT COUNT(*) as cnt FROM suppliers WHERE is_active = 1", engine)
    kpis["active_supplier_count"] = int(r["cnt"].iloc[0])

    # Active warehouse count
    r = run_query("SELECT COUNT(*) as cnt FROM warehouses WHERE is_active = 1", engine)
    kpis["active_warehouse_count"] = int(r["cnt"].iloc[0])

    # Low/Critical stock count (distinct products)
    r = run_query(
        """
        SELECT COUNT(DISTINCT product_id) as cnt
        FROM inventory
        WHERE stock_status IN ('Low', 'Critical')
        """,
        engine,
    )
    kpis["low_stock_product_count"] = int(r["cnt"].iloc[0])

    # Overall on-time delivery rate
    r = run_query(
        "SELECT ROUND(AVG(CAST(is_on_time AS REAL)) * 100, 1) as rate FROM procurement",
        engine,
    )
    kpis["on_time_delivery_pct"] = float(r["rate"].iloc[0] or 0)

    return kpis


# ---------------------------------------------------------------------------
# Inventory analytics
# ---------------------------------------------------------------------------

def get_inventory_by_category(
    engine: Engine,
    warehouse_ids: Optional[list[str]] = None,
) -> pd.DataFrame:
    """
    Aggregate inventory value and quantity by product category.

    Args:
        engine: SQLAlchemy Engine.
        warehouse_ids: Optional list of warehouse IDs to filter.

    Returns:
        DataFrame: [category, total_stock, total_value_usd, product_count]
    """
    wh_filter = ""
    if warehouse_ids:
        ids = ", ".join(f"'{w}'" for w in warehouse_ids)
        wh_filter = f"AND i.warehouse_id IN ({ids})"

    sql = f"""
        SELECT
            p.category,
            SUM(i.stock_quantity)    AS total_stock,
            SUM(i.inventory_value_usd) AS total_value_usd,
            COUNT(DISTINCT p.product_id) AS product_count
        FROM inventory i
        JOIN products p ON i.product_id = p.product_id
        WHERE p.is_active = 1 {wh_filter}
        GROUP BY p.category
        ORDER BY total_value_usd DESC
    """
    return run_query(sql, engine)


def get_low_stock_products(
    engine: Engine,
    limit: int = 20,
) -> pd.DataFrame:
    """
    Get products with stock below reorder point (Critical or Low status).

    Returns:
        DataFrame ordered by stock_quantity ascending (worst first).
    """
    sql = f"""
        SELECT
            p.product_id,
            p.product_name,
            p.category,
            p.subcategory,
            i.warehouse_id,
            i.stock_quantity,
            i.available_quantity,
            i.reorder_point,
            i.stock_status,
            i.inventory_value_usd
        FROM inventory i
        JOIN products p ON i.product_id = p.product_id
        WHERE i.stock_status IN ('Low', 'Critical')
        ORDER BY
            CASE i.stock_status WHEN 'Critical' THEN 0 ELSE 1 END,
            i.stock_quantity ASC
        LIMIT {limit}
    """
    return run_query(sql, engine)


def get_inventory_heatmap_data(engine: Engine) -> pd.DataFrame:
    """
    Pivot inventory value by warehouse × category for heatmap.

    Returns:
        Wide DataFrame with warehouses as rows, categories as columns.
    """
    sql = """
        SELECT
            i.warehouse_id,
            p.category,
            SUM(i.inventory_value_usd) AS total_value_usd
        FROM inventory i
        JOIN products p ON i.product_id = p.product_id
        GROUP BY i.warehouse_id, p.category
    """
    df = run_query(sql, engine)
    if df.empty:
        return df
    return df.pivot(index="warehouse_id", columns="category", values="total_value_usd").fillna(0)


def get_stock_status_distribution(engine: Engine) -> pd.DataFrame:
    """Get count of inventory records by stock_status."""
    sql = """
        SELECT stock_status, COUNT(*) as count
        FROM inventory
        GROUP BY stock_status
        ORDER BY count DESC
    """
    return run_query(sql, engine)


def get_top_products_by_value(engine: Engine, n: int = 15) -> pd.DataFrame:
    """Get top N products by total inventory value across all warehouses."""
    sql = f"""
        SELECT
            p.product_id,
            p.product_name,
            p.category,
            SUM(i.stock_quantity) AS total_stock,
            SUM(i.inventory_value_usd) AS total_value_usd
        FROM inventory i
        JOIN products p ON i.product_id = p.product_id
        WHERE p.is_active = 1
        GROUP BY p.product_id, p.product_name, p.category
        ORDER BY total_value_usd DESC
        LIMIT {n}
    """
    return run_query(sql, engine)


# ---------------------------------------------------------------------------
# Orders / Sales analytics
# ---------------------------------------------------------------------------

def get_monthly_orders(
    engine: Engine,
    year: Optional[int] = None,
) -> pd.DataFrame:
    """
    Monthly order volume and revenue trend.

    Args:
        engine: SQLAlchemy Engine.
        year: Optional filter by year.

    Returns:
        DataFrame: [year_month, order_count, total_revenue_usd]
    """
    year_filter = f"AND order_year = {year}" if year else ""
    sql = f"""
        SELECT
            order_year,
            order_month,
            COUNT(*) AS order_count,
            SUM(total_value_usd) AS total_revenue_usd,
            SUM(quantity) AS total_units
        FROM orders
        WHERE status != 'Cancelled' {year_filter}
        GROUP BY order_year, order_month
        ORDER BY order_year, order_month
    """
    df = run_query(sql, engine)
    if not df.empty:
        df["year_month"] = pd.to_datetime(
            df["order_year"].astype(str) + "-" + df["order_month"].astype(str).str.zfill(2)
        ).dt.strftime("%Y-%m")
    return df


def get_orders_by_status(engine: Engine) -> pd.DataFrame:
    """Get order count distribution by status."""
    sql = """
        SELECT status, COUNT(*) as count, SUM(total_value_usd) as total_value_usd
        FROM orders
        GROUP BY status
        ORDER BY count DESC
    """
    return run_query(sql, engine)


def get_top_products_by_revenue(engine: Engine, n: int = 10) -> pd.DataFrame:
    """Get top N products by delivered order revenue."""
    sql = f"""
        SELECT
            p.product_name,
            p.category,
            COUNT(o.order_id) AS order_count,
            SUM(o.quantity) AS units_sold,
            SUM(o.total_value_usd) AS total_revenue_usd
        FROM orders o
        JOIN products p ON o.product_id = p.product_id
        WHERE o.status = 'Delivered'
        GROUP BY p.product_name, p.category
        ORDER BY total_revenue_usd DESC
        LIMIT {n}
    """
    return run_query(sql, engine)


def get_orders_by_region(engine: Engine) -> pd.DataFrame:
    """Get order value breakdown by customer region."""
    sql = """
        SELECT
            customer_region,
            COUNT(*) AS order_count,
            SUM(total_value_usd) AS total_value_usd
        FROM orders
        WHERE status = 'Delivered'
        GROUP BY customer_region
        ORDER BY total_value_usd DESC
    """
    return run_query(sql, engine)


# ---------------------------------------------------------------------------
# Procurement analytics
# ---------------------------------------------------------------------------

def get_monthly_procurement(
    engine: Engine,
    year: Optional[int] = None,
) -> pd.DataFrame:
    """Monthly procurement spend and volume."""
    year_filter = f"AND po_year = {year}" if year else ""
    sql = f"""
        SELECT
            po_year,
            po_month,
            COUNT(*) AS po_count,
            SUM(total_cost_usd) AS total_cost_usd,
            SUM(quantity_ordered) AS total_units_ordered,
            ROUND(AVG(actual_lead_time_days), 1) AS avg_lead_time
        FROM procurement
        WHERE po_status != 'Cancelled' {year_filter}
        GROUP BY po_year, po_month
        ORDER BY po_year, po_month
    """
    df = run_query(sql, engine)
    if not df.empty:
        df["year_month"] = pd.to_datetime(
            df["po_year"].astype(str) + "-" + df["po_month"].astype(str).str.zfill(2)
        ).dt.strftime("%Y-%m")
    return df


def get_procurement_by_category(engine: Engine) -> pd.DataFrame:
    """Procurement spend breakdown by product category."""
    sql = """
        SELECT
            p.category,
            COUNT(pr.po_id) AS po_count,
            SUM(pr.total_cost_usd) AS total_cost_usd,
            ROUND(AVG(pr.actual_lead_time_days), 1) AS avg_lead_time
        FROM procurement pr
        JOIN products p ON pr.product_id = p.product_id
        GROUP BY p.category
        ORDER BY total_cost_usd DESC
    """
    return run_query(sql, engine)


def get_lead_time_distribution(engine: Engine) -> pd.DataFrame:
    """Lead time frequency distribution for histogram."""
    sql = """
        SELECT actual_lead_time_days
        FROM procurement
        WHERE actual_lead_time_days > 0 AND actual_lead_time_days < 100
    """
    return run_query(sql, engine)


# ---------------------------------------------------------------------------
# Supplier analytics
# ---------------------------------------------------------------------------

def get_supplier_performance(engine: Engine) -> pd.DataFrame:
    """
    Full supplier performance table with actuals from procurement records.
    """
    sql = """
        SELECT
            s.supplier_id,
            s.supplier_name,
            s.country,
            s.avg_lead_time_days AS master_lead_time,
            s.defect_rate_pct,
            s.on_time_delivery_pct AS master_ontime_pct,
            s.performance_tier,
            COUNT(p.po_id) AS total_pos,
            ROUND(AVG(p.actual_lead_time_days), 1) AS actual_avg_lead_time,
            ROUND(AVG(CAST(p.is_on_time AS REAL)) * 100, 1) AS actual_ontime_pct,
            ROUND(AVG(p.fill_rate_pct), 1) AS avg_fill_rate_pct,
            SUM(p.total_cost_usd) AS total_spend_usd
        FROM suppliers s
        LEFT JOIN procurement p ON s.supplier_id = p.supplier_id
        WHERE s.is_active = 1
        GROUP BY s.supplier_id, s.supplier_name, s.country,
                 s.avg_lead_time_days, s.defect_rate_pct,
                 s.on_time_delivery_pct, s.performance_tier
        ORDER BY actual_ontime_pct DESC
    """
    return run_query(sql, engine)


def get_supplier_lead_time_comparison(engine: Engine) -> pd.DataFrame:
    """Compare master vs actual lead times per supplier."""
    sql = """
        SELECT
            s.supplier_name,
            s.avg_lead_time_days AS master_lead_time,
            ROUND(AVG(p.actual_lead_time_days), 1) AS actual_avg_lead_time,
            s.country
        FROM suppliers s
        JOIN procurement p ON s.supplier_id = p.supplier_id
        WHERE s.is_active = 1
        GROUP BY s.supplier_id, s.supplier_name, s.avg_lead_time_days, s.country
        ORDER BY actual_avg_lead_time DESC
        LIMIT 15
    """
    return run_query(sql, engine)


# ---------------------------------------------------------------------------
# Warehouse analytics
# ---------------------------------------------------------------------------

def get_warehouse_utilization(engine: Engine) -> pd.DataFrame:
    """Warehouse capacity vs utilization summary."""
    sql = """
        SELECT
            w.warehouse_id,
            w.warehouse_name,
            w.city,
            w.region,
            w.capacity_units,
            w.current_utilization_pct,
            w.used_capacity_units,
            w.utilization_status,
            w.operating_cost_usd_month,
            COUNT(DISTINCT i.product_id) AS product_count,
            SUM(i.stock_quantity) AS total_stock_units,
            SUM(i.inventory_value_usd) AS total_inventory_value
        FROM warehouses w
        LEFT JOIN inventory i ON w.warehouse_id = i.warehouse_id
        WHERE w.is_active = 1
        GROUP BY w.warehouse_id, w.warehouse_name, w.city, w.region,
                 w.capacity_units, w.current_utilization_pct, w.used_capacity_units,
                 w.utilization_status, w.operating_cost_usd_month
        ORDER BY w.current_utilization_pct DESC
    """
    return run_query(sql, engine)


def get_warehouse_category_breakdown(engine: Engine) -> pd.DataFrame:
    """Inventory value per warehouse broken down by category (for treemap)."""
    sql = """
        SELECT
            w.warehouse_name,
            p.category,
            SUM(i.inventory_value_usd) AS inventory_value_usd,
            SUM(i.stock_quantity) AS stock_quantity
        FROM inventory i
        JOIN warehouses w ON i.warehouse_id = w.warehouse_id
        JOIN products p ON i.product_id = p.product_id
        GROUP BY w.warehouse_name, p.category
    """
    return run_query(sql, engine)


# ---------------------------------------------------------------------------
# Business insights generator
# ---------------------------------------------------------------------------

def generate_business_insights(engine: Engine) -> list[dict[str, str]]:
    """
    Auto-generate business insights for the Analytics page.

    Each insight has:
      - type: 'success' | 'warning' | 'danger' | 'info'
      - icon: emoji
      - title: short headline
      - detail: data-backed sentence

    Returns:
        List of insight dictionaries.
    """
    insights: list[dict[str, str]] = []

    # 1. Highest inventory value product
    top_prod = run_query(
        """
        SELECT p.product_name, SUM(i.inventory_value_usd) as val
        FROM inventory i JOIN products p ON i.product_id = p.product_id
        GROUP BY p.product_name ORDER BY val DESC LIMIT 1
        """,
        engine,
    )
    if not top_prod.empty:
        insights.append(
            {
                "type": "info",
                "icon": "💰",
                "title": "Highest Inventory Value",
                "detail": f"{top_prod['product_name'].iloc[0]} holds "
                          f"${top_prod['val'].iloc[0]:,.0f} in inventory value.",
            }
        )

    # 2. Critical stock alert
    critical = run_query(
        """
        SELECT COUNT(DISTINCT product_id) as cnt FROM inventory
        WHERE stock_status = 'Critical'
        """,
        engine,
    )
    if not critical.empty and critical["cnt"].iloc[0] > 0:
        insights.append(
            {
                "type": "danger",
                "icon": "🚨",
                "title": "Critical Stock Alert",
                "detail": f"{critical['cnt'].iloc[0]} products are at critical stock levels "
                          "and require immediate replenishment.",
            }
        )

    # 3. Best performing supplier
    best_sup = run_query(
        """
        SELECT s.supplier_name, ROUND(AVG(CAST(p.is_on_time AS REAL))*100,1) as pct
        FROM procurement p JOIN suppliers s ON p.supplier_id = s.supplier_id
        WHERE s.is_active = 1
        GROUP BY s.supplier_name
        ORDER BY pct DESC LIMIT 1
        """,
        engine,
    )
    if not best_sup.empty:
        insights.append(
            {
                "type": "success",
                "icon": "🏆",
                "title": "Top Performing Supplier",
                "detail": f"{best_sup['supplier_name'].iloc[0]} achieves "
                          f"{best_sup['pct'].iloc[0]}% on-time delivery rate — best in network.",
            }
        )

    # 4. Worst lead time supplier
    worst_sup = run_query(
        """
        SELECT s.supplier_name, ROUND(AVG(p.actual_lead_time_days),1) as lt
        FROM procurement p JOIN suppliers s ON p.supplier_id = s.supplier_id
        WHERE s.is_active = 1
        GROUP BY s.supplier_name
        ORDER BY lt DESC LIMIT 1
        """,
        engine,
    )
    if not worst_sup.empty:
        insights.append(
            {
                "type": "warning",
                "icon": "⏳",
                "title": "Longest Lead Time Supplier",
                "detail": f"{worst_sup['supplier_name'].iloc[0]} has an average lead time of "
                          f"{worst_sup['lt'].iloc[0]} days — consider dual-sourcing.",
            }
        )

    # 5. Most utilized warehouse
    top_wh = run_query(
        """
        SELECT warehouse_name, current_utilization_pct
        FROM warehouses ORDER BY current_utilization_pct DESC LIMIT 1
        """,
        engine,
    )
    if not top_wh.empty:
        pct = top_wh["current_utilization_pct"].iloc[0]
        level = "warning" if pct > 85 else "info"
        insights.append(
            {
                "type": level,
                "icon": "🏭",
                "title": "Highest Warehouse Utilization",
                "detail": f"{top_wh['warehouse_name'].iloc[0]} is at "
                          f"{pct:.1f}% capacity — "
                          + ("consider overflow planning." if pct > 85 else "within safe operating range."),
            }
        )

    # 6. Top revenue category
    top_cat = run_query(
        """
        SELECT p.category, SUM(o.total_value_usd) as rev
        FROM orders o JOIN products p ON o.product_id = p.product_id
        WHERE o.status = 'Delivered'
        GROUP BY p.category ORDER BY rev DESC LIMIT 1
        """,
        engine,
    )
    if not top_cat.empty:
        insights.append(
            {
                "type": "success",
                "icon": "📈",
                "title": "Top Revenue Category",
                "detail": f"{top_cat['category'].iloc[0]} generated "
                          f"${top_cat['rev'].iloc[0]:,.0f} in delivered order revenue.",
            }
        )

    # 7. On-time delivery trend
    ontime = run_query(
        "SELECT ROUND(AVG(CAST(is_on_time AS REAL))*100,1) as rate FROM procurement",
        engine,
    )
    if not ontime.empty:
        rate = float(ontime["rate"].iloc[0] or 0)
        level = "success" if rate >= 85 else ("warning" if rate >= 70 else "danger")
        insights.append(
            {
                "type": level,
                "icon": "🚚",
                "title": "Overall On-Time Delivery Rate",
                "detail": f"Network-wide on-time delivery stands at {rate}%. "
                          + ("Performance is excellent." if rate >= 85 else "Room for supplier negotiation."),
            }
        )

    # 8. Overstock alert
    overstock = run_query(
        """
        SELECT COUNT(DISTINCT product_id) as cnt FROM inventory
        WHERE stock_status = 'Overstock'
        """,
        engine,
    )
    if not overstock.empty and overstock["cnt"].iloc[0] > 0:
        insights.append(
            {
                "type": "warning",
                "icon": "📦",
                "title": "Overstock Products",
                "detail": f"{overstock['cnt'].iloc[0]} products exceed 3× their reorder point. "
                          "Review replenishment schedules to free working capital.",
            }
        )

    return insights


# ---------------------------------------------------------------------------
# KPI trend: month-over-month comparison
# ---------------------------------------------------------------------------

def get_kpi_trends(engine: Engine) -> dict[str, dict]:
    """
    Compute current-month vs previous-month comparison for key KPIs.

    Returns a dict of kpi_name → {current, previous, delta_pct, trend}
    where trend is 'up' | 'down' | 'flat'.
    """
    # Determine the two most recent months in the orders table
    months = run_query(
        """
        SELECT DISTINCT order_year, order_month
        FROM orders
        ORDER BY order_year DESC, order_month DESC
        LIMIT 2
        """,
        engine,
    )
    if months.empty or len(months) < 2:
        return {}

    cur_y, cur_m = int(months.iloc[0]["order_year"]), int(months.iloc[0]["order_month"])
    prv_y, prv_m = int(months.iloc[1]["order_year"]), int(months.iloc[1]["order_month"])

    def _period_orders(year: int, month: int) -> pd.DataFrame:
        return run_query(
            f"""
            SELECT COUNT(*) as orders, SUM(total_value_usd) as revenue
            FROM orders
            WHERE order_year = {year} AND order_month = {month}
              AND status != 'Cancelled'
            """,
            engine,
        )

    def _period_proc(year: int, month: int) -> pd.DataFrame:
        return run_query(
            f"""
            SELECT SUM(total_cost_usd) as spend, ROUND(AVG(actual_lead_time_days),1) as lt
            FROM procurement
            WHERE po_year = {year} AND po_month = {month}
              AND po_status != 'Cancelled'
            """,
            engine,
        )

    cur_o = _period_orders(cur_y, cur_m)
    prv_o = _period_orders(prv_y, prv_m)
    cur_p = _period_proc(cur_y, cur_m)
    prv_p = _period_proc(prv_y, prv_m)

    def _delta(cur: float, prv: float) -> dict:
        if prv == 0:
            return {"current": cur, "previous": prv, "delta_pct": 0.0, "trend": "flat"}
        d = (cur - prv) / abs(prv) * 100
        return {
            "current": cur,
            "previous": prv,
            "delta_pct": round(d, 1),
            "trend": "up" if d > 1 else ("down" if d < -1 else "flat"),
        }

    trends: dict[str, dict] = {}

    cur_rev = float(cur_o["revenue"].iloc[0] or 0)
    prv_rev = float(prv_o["revenue"].iloc[0] or 0)
    trends["monthly_revenue"] = _delta(cur_rev, prv_rev)

    cur_ord = float(cur_o["orders"].iloc[0] or 0)
    prv_ord = float(prv_o["orders"].iloc[0] or 0)
    trends["monthly_orders"] = _delta(cur_ord, prv_ord)

    cur_sp = float(cur_p["spend"].iloc[0] or 0)
    prv_sp = float(prv_p["spend"].iloc[0] or 0)
    trends["monthly_spend"] = _delta(cur_sp, prv_sp)

    cur_lt = float(cur_p["lt"].iloc[0] or 0)
    prv_lt = float(prv_p["lt"].iloc[0] or 0)
    trends["lead_time"] = _delta(cur_lt, prv_lt)

    return trends


# ---------------------------------------------------------------------------
# ABC Inventory Classification
# ---------------------------------------------------------------------------

def get_abc_classification(engine: Engine) -> pd.DataFrame:
    """
    Classify products into A / B / C tiers by inventory value contribution.

    ABC logic (standard Pareto):
      A: top 80% of cumulative inventory value  (~20% of SKUs)
      B: next 15% of cumulative value           (~30% of SKUs)
      C: remaining 5%                           (~50% of SKUs)

    Returns:
        DataFrame with [product_id, product_name, category, total_value_usd,
                        value_share_pct, cumulative_pct, abc_class]
    """
    sql = """
        SELECT
            p.product_id,
            p.product_name,
            p.category,
            SUM(i.inventory_value_usd) AS total_value_usd
        FROM inventory i
        JOIN products p ON i.product_id = p.product_id
        WHERE p.is_active = 1
        GROUP BY p.product_id, p.product_name, p.category
        ORDER BY total_value_usd DESC
    """
    df = run_query(sql, engine)
    if df.empty:
        return df

    total = df["total_value_usd"].sum()
    df["value_share_pct"] = (df["total_value_usd"] / total * 100).round(2)
    df["cumulative_pct"] = df["value_share_pct"].cumsum().round(2)

    df["abc_class"] = df["cumulative_pct"].apply(
        lambda x: "A" if x <= 80 else ("B" if x <= 95 else "C")
    )
    return df


# ---------------------------------------------------------------------------
# Slow-moving & fast-moving inventory
# ---------------------------------------------------------------------------

def get_slow_moving_products(engine: Engine, n: int = 15) -> pd.DataFrame:
    """
    Identify slow-moving products: high inventory, low order volume.

    Slow movers = stock_quantity > 2 × reorder_point AND low sales velocity.
    These tie up working capital with minimal revenue contribution.
    """
    sql = f"""
        SELECT
            p.product_id,
            p.product_name,
            p.category,
            SUM(i.stock_quantity)          AS total_stock,
            SUM(i.inventory_value_usd)     AS inventory_value_usd,
            COALESCE(o.units_sold, 0)      AS units_sold_ytd,
            COALESCE(o.order_count, 0)     AS order_count,
            i_avg.avg_reorder_point        AS avg_reorder_point
        FROM inventory i
        JOIN products p ON i.product_id = p.product_id
        JOIN (
            SELECT product_id, AVG(reorder_point) AS avg_reorder_point
            FROM inventory GROUP BY product_id
        ) i_avg ON i_avg.product_id = i.product_id
        LEFT JOIN (
            SELECT product_id,
                   SUM(quantity) AS units_sold,
                   COUNT(order_id) AS order_count
            FROM orders
            WHERE status = 'Delivered'
            GROUP BY product_id
        ) o ON o.product_id = p.product_id
        WHERE p.is_active = 1
        GROUP BY p.product_id, p.product_name, p.category,
                 o.units_sold, o.order_count, i_avg.avg_reorder_point
        HAVING total_stock > i_avg.avg_reorder_point * 2
        ORDER BY inventory_value_usd DESC, units_sold_ytd ASC
        LIMIT {n}
    """
    df = run_query(sql, engine)
    if not df.empty and "inventory_value_usd" in df.columns:
        df["stock_to_sales_ratio"] = (
            df["total_stock"] / df["units_sold_ytd"].replace(0, 1)
        ).round(1)
    return df


def get_fast_moving_products(engine: Engine, n: int = 15) -> pd.DataFrame:
    """
    Identify fast-moving products: high sales velocity relative to stock.

    Fast movers = high order frequency + low days-of-stock-remaining.
    These drive revenue but carry stockout risk.
    """
    sql = f"""
        SELECT
            p.product_id,
            p.product_name,
            p.category,
            COUNT(o.order_id)              AS order_count,
            SUM(o.quantity)                AS units_sold,
            SUM(o.total_value_usd)         AS revenue_usd,
            SUM(i.stock_quantity)          AS current_stock,
            AVG(i.reorder_point)           AS avg_reorder_point
        FROM orders o
        JOIN products p ON o.product_id = p.product_id
        JOIN inventory i ON i.product_id = p.product_id
        WHERE o.status = 'Delivered' AND p.is_active = 1
        GROUP BY p.product_id, p.product_name, p.category
        ORDER BY order_count DESC, units_sold DESC
        LIMIT {n}
    """
    df = run_query(sql, engine)
    if not df.empty:
        df["revenue_usd"] = df["revenue_usd"].round(2)
        df["avg_reorder_point"] = df["avg_reorder_point"].round(0)
    return df


def get_overstock_products(engine: Engine, n: int = 15) -> pd.DataFrame:
    """Products with stock > 3× reorder point (working capital at risk)."""
    sql = f"""
        SELECT
            p.product_name,
            p.category,
            SUM(i.stock_quantity)       AS total_stock,
            AVG(i.reorder_point)        AS reorder_point,
            SUM(i.inventory_value_usd)  AS inventory_value_usd,
            ROUND(SUM(i.stock_quantity) / AVG(i.reorder_point), 1) AS stock_to_reorder_ratio
        FROM inventory i
        JOIN products p ON i.product_id = p.product_id
        WHERE i.stock_status = 'Overstock' AND p.is_active = 1
        GROUP BY p.product_name, p.category
        ORDER BY stock_to_reorder_ratio DESC
        LIMIT {n}
    """
    return run_query(sql, engine)


# ---------------------------------------------------------------------------
# Executive Summary
# ---------------------------------------------------------------------------

def get_executive_summary(engine: Engine) -> list[dict[str, str]]:
    """
    Generate a concise executive summary for the Overview page.

    Returns a list of bullet-point findings suitable for a C-suite briefing.
    Each item: {category, icon, headline, detail, status}
    """
    summary: list[dict[str, str]] = []

    # 1. Inventory health
    inv = run_query(
        """
        SELECT
            COUNT(DISTINCT CASE WHEN stock_status IN ('Low','Critical') THEN product_id END) as at_risk,
            COUNT(DISTINCT CASE WHEN stock_status = 'Overstock' THEN product_id END) as overstock,
            COUNT(DISTINCT product_id) as total
        FROM inventory
        """,
        engine,
    )
    if not inv.empty:
        at_risk = int(inv["at_risk"].iloc[0])
        over = int(inv["overstock"].iloc[0])
        total = int(inv["total"].iloc[0])
        health_pct = round((total - at_risk) / max(total, 1) * 100, 1)
        status = "danger" if at_risk > total * 0.2 else ("warning" if at_risk > total * 0.1 else "success")
        summary.append({
            "category": "Inventory Health",
            "icon": "📦",
            "headline": f"{health_pct}% of SKUs at healthy stock levels",
            "detail": f"{at_risk} products require replenishment · {over} products are overstocked (capital tied up)",
            "status": status,
        })

    # 2. Top inventory category
    top_cat_inv = run_query(
        """
        SELECT p.category, SUM(i.inventory_value_usd) as val
        FROM inventory i JOIN products p ON i.product_id = p.product_id
        GROUP BY p.category ORDER BY val DESC LIMIT 1
        """,
        engine,
    )
    if not top_cat_inv.empty:
        summary.append({
            "category": "Capital Concentration",
            "icon": "💰",
            "headline": f"{top_cat_inv['category'].iloc[0]} is the highest-value inventory category",
            "detail": f"${top_cat_inv['val'].iloc[0]:,.0f} in inventory value — review if aligned with demand forecast",
            "status": "info",
        })

    # 3. Warehouse risk
    wh_risk = run_query(
        """
        SELECT warehouse_name, current_utilization_pct
        FROM warehouses WHERE current_utilization_pct > 85 ORDER BY current_utilization_pct DESC LIMIT 1
        """,
        engine,
    )
    if not wh_risk.empty:
        summary.append({
            "category": "Warehouse Risk",
            "icon": "🏭",
            "headline": f"{wh_risk['warehouse_name'].iloc[0]} at {wh_risk['current_utilization_pct'].iloc[0]:.0f}% capacity",
            "detail": "Exceeds 85% threshold. Risk of congestion and delayed outbound. Evaluate overflow or redistribution.",
            "status": "warning",
        })
    else:
        summary.append({
            "category": "Warehouse Operations",
            "icon": "🏭",
            "headline": "All warehouses operating within safe capacity",
            "detail": "No facility exceeds 85% utilization. Storage costs remain optimized.",
            "status": "success",
        })

    # 4. Procurement performance
    proc_perf = run_query(
        """
        SELECT
            ROUND(AVG(CAST(is_on_time AS REAL))*100, 1) as ontime_pct,
            ROUND(AVG(actual_lead_time_days), 1) as avg_lt
        FROM procurement WHERE po_status != 'Cancelled'
        """,
        engine,
    )
    if not proc_perf.empty:
        ontime = float(proc_perf["ontime_pct"].iloc[0] or 0)
        lt = float(proc_perf["avg_lt"].iloc[0] or 0)
        pstatus = "success" if ontime >= 85 else ("warning" if ontime >= 70 else "danger")
        summary.append({
            "category": "Procurement Performance",
            "icon": "🚚",
            "headline": f"{ontime}% on-time delivery · {lt:.1f}-day average lead time",
            "detail": (
                "Supplier reliability is excellent. Maintain current sourcing strategy."
                if ontime >= 85 else
                f"On-time delivery below target (85%). {100 - ontime:.1f}% of POs are delayed — escalate with procurement team."
            ),
            "status": pstatus,
        })

    # 5. Supplier with longest lead time
    worst_lt = run_query(
        """
        SELECT s.supplier_name, s.country, ROUND(AVG(p.actual_lead_time_days),1) as lt
        FROM procurement p JOIN suppliers s ON p.supplier_id = s.supplier_id
        WHERE s.is_active = 1
        GROUP BY s.supplier_name, s.country ORDER BY lt DESC LIMIT 1
        """,
        engine,
    )
    if not worst_lt.empty:
        summary.append({
            "category": "Supply Chain Risk",
            "icon": "⚠️",
            "headline": f"{worst_lt['supplier_name'].iloc[0]} ({worst_lt['country'].iloc[0]}) has {worst_lt['lt'].iloc[0]}-day lead time",
            "detail": "Longest in network. Consider dual-sourcing or increasing safety stock for SKUs sourced from this supplier.",
            "status": "warning",
        })

    # 6. Revenue trend signal
    recent_rev = run_query(
        """
        SELECT order_year, order_month, SUM(total_value_usd) as rev
        FROM orders WHERE status != 'Cancelled'
        GROUP BY order_year, order_month
        ORDER BY order_year DESC, order_month DESC LIMIT 3
        """,
        engine,
    )
    if not recent_rev.empty and len(recent_rev) >= 2:
        cur_rev = float(recent_rev.iloc[0]["rev"])
        prv_rev = float(recent_rev.iloc[1]["rev"])
        delta = (cur_rev - prv_rev) / max(prv_rev, 1) * 100
        arrow = "↑" if delta > 0 else "↓"
        rstatus = "success" if delta > 0 else "warning"
        summary.append({
            "category": "Revenue Trend",
            "icon": "📈" if delta > 0 else "📉",
            "headline": f"Order revenue {arrow} {abs(delta):.1f}% vs prior month (${cur_rev:,.0f})",
            "detail": (
                "Positive momentum. Ensure inventory is adequate to support continued demand growth."
                if delta > 0 else
                "Revenue declined. Review demand signals and adjust procurement plan accordingly."
            ),
            "status": rstatus,
        })

    return summary


# ---------------------------------------------------------------------------
# Management Recommendations (per page)
# ---------------------------------------------------------------------------

def get_recommendations(engine: Engine, page: str = "overview") -> list[dict[str, str]]:
    """
    Auto-generate data-driven management recommendations for a given page.

    Args:
        engine: SQLAlchemy Engine.
        page: Page context — 'overview' | 'inventory' | 'procurement' |
              'suppliers' | 'warehouses' | 'analytics'

    Returns:
        List of {priority, icon, action, rationale} dicts.
    """
    recs: list[dict[str, str]] = []

    if page in ("overview", "inventory"):
        # Critical stock
        crit = run_query(
            "SELECT COUNT(DISTINCT product_id) as n FROM inventory WHERE stock_status = 'Critical'",
            engine,
        )
        if not crit.empty and int(crit["n"].iloc[0]) > 0:
            recs.append({
                "priority": "HIGH",
                "icon": "🚨",
                "action": f"Initiate emergency replenishment for {int(crit['n'].iloc[0])} critical-stock products",
                "rationale": "Stock below 50% of reorder point. Risk of stockout within 48–72 hours.",
            })

        # Overstock
        over = run_query(
            """
            SELECT p.category, COUNT(DISTINCT i.product_id) as n, SUM(i.inventory_value_usd) as val
            FROM inventory i JOIN products p ON i.product_id = p.product_id
            WHERE i.stock_status = 'Overstock' GROUP BY p.category ORDER BY val DESC LIMIT 1
            """,
            engine,
        )
        if not over.empty and int(over["n"].iloc[0]) > 0:
            recs.append({
                "priority": "MEDIUM",
                "icon": "📦",
                "action": f"Review replenishment schedule for {over['category'].iloc[0]} — {int(over['n'].iloc[0])} SKUs overstocked",
                "rationale": f"${float(over['val'].iloc[0]):,.0f} in excess inventory. Pause POs and promote excess stock to reduce holding cost.",
            })

    if page in ("overview", "procurement"):
        # Low on-time delivery
        ot = run_query(
            "SELECT ROUND(AVG(CAST(is_on_time AS REAL))*100,1) as rate FROM procurement",
            engine,
        )
        rate = float(ot["rate"].iloc[0] or 0)
        if rate < 85:
            recs.append({
                "priority": "HIGH" if rate < 70 else "MEDIUM",
                "icon": "🤝",
                "action": f"Negotiate SLA improvement with underperforming suppliers (current on-time: {rate}%)",
                "rationale": "Target is 85%+ on-time delivery. Below-target performance increases stockout risk and expediting costs.",
            })

        # High lead time category
        lt_cat = run_query(
            """
            SELECT p.category, ROUND(AVG(pr.actual_lead_time_days),1) as lt
            FROM procurement pr JOIN products p ON pr.product_id = p.product_id
            GROUP BY p.category ORDER BY lt DESC LIMIT 1
            """,
            engine,
        )
        if not lt_cat.empty:
            recs.append({
                "priority": "LOW",
                "icon": "⏳",
                "action": f"Increase safety stock for {lt_cat['category'].iloc[0]} (avg lead time: {lt_cat['lt'].iloc[0]} days)",
                "rationale": "Long sourcing lead time requires higher buffer stock to prevent stockouts during replenishment cycle.",
            })

    if page in ("overview", "suppliers"):
        # Poor performance tier suppliers
        poor = run_query(
            "SELECT COUNT(*) as n FROM suppliers WHERE performance_tier IN ('Poor','Fair') AND is_active = 1",
            engine,
        )
        if not poor.empty and int(poor["n"].iloc[0]) > 0:
            recs.append({
                "priority": "MEDIUM",
                "icon": "⚠️",
                "action": f"Place {int(poor['n'].iloc[0])} Poor/Fair-rated suppliers on performance improvement plan",
                "rationale": "Supplier risk diversification required. Consider alternative sourcing for critical categories.",
            })

    if page == "warehouses":
        # High utilization
        hi = run_query(
            "SELECT warehouse_name, current_utilization_pct FROM warehouses WHERE current_utilization_pct > 85",
            engine,
        )
        if not hi.empty:
            for _, row in hi.iterrows():
                recs.append({
                    "priority": "HIGH",
                    "icon": "🏭",
                    "action": f"Redistribute inventory from {row['warehouse_name']} ({row['current_utilization_pct']:.0f}% full)",
                    "rationale": "Capacity above 85% increases pick/pack errors and slows outbound. Target 70–80% for operational efficiency.",
                })

        # Low utilization
        lo = run_query(
            "SELECT warehouse_name, current_utilization_pct FROM warehouses WHERE current_utilization_pct < 50",
            engine,
        )
        if not lo.empty:
            recs.append({
                "priority": "LOW",
                "icon": "💡",
                "action": f"Evaluate sub-leasing or consolidating underutilized warehouse space",
                "rationale": f"{len(lo)} facilities below 50% utilization. Fixed operating costs are inefficient at low throughput.",
            })

    if page == "analytics":
        recs.append({
            "priority": "MEDIUM",
            "icon": "📊",
            "action": "Implement monthly S&OP (Sales & Operations Planning) review cycle",
            "rationale": "Trend data shows demand variability. Structured S&OP will align procurement with sales forecasts.",
        })
        recs.append({
            "priority": "LOW",
            "icon": "🔄",
            "action": "Introduce demand-driven replenishment for Class A inventory items",
            "rationale": "ABC analysis shows top 20% SKUs drive 80% of value. Prioritizing these reduces working capital risk.",
        })

    return recs


# ---------------------------------------------------------------------------
# Main — verify all analytics run cleanly
# ---------------------------------------------------------------------------

if __name__ == "__main__":

    engine = get_engine()

    print("=" * 55)
    print("  Analytics Engine — Verification Run")
    print("=" * 55)

    print("\n--- KPI Summary ---")
    kpis = get_kpi_summary(engine)
    for key, val in kpis.items():
        print(f"  {key:<35} = {val}")

    print("\n--- Low Stock Products ---")
    low = get_low_stock_products(engine, limit=5)
    print(low[["product_name", "stock_quantity", "reorder_point", "stock_status"]].to_string(index=False))

    print("\n--- Top Products by Revenue ---")
    top = get_top_products_by_revenue(engine, n=5)
    print(top.to_string(index=False))

    print("\n--- Business Insights ---")
    for insight in generate_business_insights(engine):
        print(f"  {insight['icon']} [{insight['type'].upper()}] {insight['title']}: {insight['detail']}")

    print("\n✅ Analytics engine verified successfully")
