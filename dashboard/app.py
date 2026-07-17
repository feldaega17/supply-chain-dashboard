"""
app.py
======
Supply Chain Inventory & Procurement Analytics Dashboard
Internal FMCG Management Dashboard — Production Edition

Pages:
  1. Overview    — Executive Summary, enhanced KPI cards, key charts, alerts
  2. Inventory   — ABC classification, slow/fast movers, stock status, valuation
  3. Procurement — Spend trend, lead time, category breakdown, PO analysis
  4. Suppliers   — Scorecard, performance scatter, reliability ranking
  5. Warehouses  — Capacity utilization, distribution, operating efficiency
  6. Analytics   — Business insights, trend analysis, data export
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.analytics import (
    generate_business_insights,
    get_abc_classification,
    get_executive_summary,
    get_fast_moving_products,
    get_inventory_by_category,
    get_inventory_heatmap_data,
    get_kpi_summary,
    get_kpi_trends,
    get_lead_time_distribution,
    get_low_stock_products,
    get_monthly_orders,
    get_monthly_procurement,
    get_orders_by_region,
    get_orders_by_status,
    get_overstock_products,
    get_procurement_by_category,
    get_recommendations,
    get_slow_moving_products,
    get_stock_status_distribution,
    get_supplier_lead_time_comparison,
    get_supplier_performance,
    get_top_products_by_revenue,
    get_top_products_by_value,
    get_warehouse_category_breakdown,
    get_warehouse_utilization,
)
from src.config import (
    CHART_COLORS,
    COLOR_ACCENT,
    COLOR_BG,
    COLOR_CARD,
    COLOR_DANGER,
    COLOR_MUTED,
    COLOR_SUCCESS,
    COLOR_TEXT,
    COLOR_WARNING,
    PAGE_ICON,
    PAGE_TITLE,
    PLOTLY_TEMPLATE,
)
from src.utils import (
    apply_chart_style,
    chart_caption,
    enhanced_kpi_card,
    executive_summary_card,
    fmt_currency,
    fmt_number,
    fmt_pct,
    get_cached_engine,
    get_chart_colors,
    get_filter_options,
    insight_card_html,
    load_kpis,
    load_table,
    recommendation_panel,
    status_badge,
    trend_badge_html,
)

# =============================================================================
# PAGE CONFIGURATION
# =============================================================================

st.set_page_config(
    page_title=PAGE_TITLE,
    page_icon=PAGE_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)

# =============================================================================
# DESIGN SYSTEM — CSS
# =============================================================================

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:ital,wght@0,300;0,400;0,500;0,600;0,700;0,800&display=swap');

/* ── Root ── */
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* ── App background ── */
.stApp { background-color: #0d1117; }

/* ── Main content padding ── */
.main .block-container { padding: 24px 32px 40px; max-width: 100%; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0f1923 0%, #0a0f14 100%);
    border-right: 1px solid rgba(255,255,255,0.05);
}
[data-testid="stSidebar"] * { color: #c9d1d9 !important; }

/* ── Native metric override ── */
[data-testid="metric-container"] {
    background: linear-gradient(135deg, #161b22 0%, #1c2128 100%);
    border: 1px solid rgba(255,255,255,0.07);
    border-radius: 12px;
    padding: 16px 20px;
    transition: transform 0.2s, box-shadow 0.2s;
}
[data-testid="metric-container"]:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 24px rgba(0,180,216,0.1);
}
[data-testid="stMetricLabel"] {
    color: #8b949e !important;
    font-size: 11px !important;
    font-weight: 600 !important;
    letter-spacing: 0.7px;
    text-transform: uppercase;
}
[data-testid="stMetricValue"] {
    color: #e6edf3 !important;
    font-size: 24px !important;
    font-weight: 700 !important;
}
[data-testid="stMetricDelta"] { font-size: 11px !important; font-weight: 600 !important; }

/* ── Section headers ── */
.section-header {
    font-size: 14px;
    font-weight: 700;
    color: #e6edf3;
    border-left: 3px solid #00b4d8;
    padding-left: 10px;
    margin-bottom: 14px;
    margin-top: 4px;
    letter-spacing: 0.3px;
    text-transform: uppercase;
}

/* ── Page title ── */
.page-title {
    font-size: 26px;
    font-weight: 800;
    color: #e6edf3;
    margin-bottom: 2px;
    letter-spacing: -0.5px;
}
.page-subtitle {
    font-size: 13px;
    color: #8b949e;
    margin-bottom: 22px;
    font-weight: 400;
}

/* ── Executive summary header ── */
.exec-header {
    background: linear-gradient(135deg, rgba(0,180,216,0.08) 0%, rgba(6,214,160,0.05) 100%);
    border: 1px solid rgba(0,180,216,0.15);
    border-radius: 14px;
    padding: 16px 20px 8px;
    margin-bottom: 20px;
}
.exec-title {
    font-size: 13px;
    font-weight: 700;
    color: #00b4d8;
    text-transform: uppercase;
    letter-spacing: 1px;
    margin-bottom: 4px;
}
.exec-subtitle {
    font-size: 11px;
    color: #8b949e;
    margin-bottom: 14px;
}

/* ── Divider ── */
hr { border-color: rgba(255,255,255,0.05) !important; margin: 20px 0 !important; }

/* ── Table ── */
.stDataFrame { border-radius: 8px; overflow: hidden; }

/* ── Plotly containers ── */
.js-plotly-plot { border-radius: 12px; overflow: hidden; }

/* ── Radio buttons (nav) ── */
[data-testid="stSidebar"] [data-testid="stRadio"] label {
    font-size: 13px !important;
    padding: 6px 0 !important;
}

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: #0d1117; }
::-webkit-scrollbar-thumb { background: #30363d; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #484f58; }

/* ── Multiselect tags ── */
[data-testid="stMultiSelect"] [data-baseweb="tag"] {
    background: rgba(0,180,216,0.15) !important;
    border: 1px solid rgba(0,180,216,0.3) !important;
}

/* ── Button ── */
.stButton button {
    background: linear-gradient(135deg, rgba(0,180,216,0.15), rgba(6,214,160,0.1));
    border: 1px solid rgba(0,180,216,0.3);
    color: #00b4d8;
    border-radius: 8px;
    font-weight: 600;
    font-size: 13px;
    transition: all 0.2s;
}
.stButton button:hover {
    background: rgba(0,180,216,0.25);
    border-color: #00b4d8;
    transform: translateY(-1px);
}

/* ── ABC badges ── */
.abc-a { color: #06d6a0; font-weight: 700; }
.abc-b { color: #00b4d8; font-weight: 700; }
.abc-c { color: #8b949e; font-weight: 600; }

/* ── Tabs ── */
[data-testid="stTabs"] [data-baseweb="tab"] {
    font-size: 13px !important;
    font-weight: 600 !important;
    color: #8b949e !important;
}
[data-testid="stTabs"] [aria-selected="true"] {
    color: #00b4d8 !important;
    border-bottom-color: #00b4d8 !important;
}
</style>
""",
    unsafe_allow_html=True,
)


# =============================================================================
# CONSTANTS & HELPERS
# =============================================================================

# Professional business color palette (semantic)
C_GREEN  = "#06d6a0"   # Healthy / Success / Positive
C_TEAL   = "#00b4d8"   # Information / Neutral accent
C_YELLOW = "#ffd166"   # Warning / Caution
C_RED    = "#ef476f"   # Critical / Danger / Alert
C_BLUE   = "#0f4c81"   # Secondary information
C_MUTED  = "#8b949e"   # Inactive / Subtitles
C_TEXT   = "#e6edf3"   # Primary text

STATUS_COLOR_MAP = {
    "Critical":  C_RED,
    "Low":       C_YELLOW,
    "Normal":    C_GREEN,
    "Overstock": C_TEAL,
    "Excellent": C_GREEN,
    "Good":      C_TEAL,
    "Fair":      C_YELLOW,
    "Poor":      C_RED,
    "High":      C_RED,
    "Moderate":  C_YELLOW,
    "Low_util":  C_GREEN,
}


@st.cache_resource(show_spinner=False)
def get_engine():
    from src.database import get_engine as _get_engine
    return _get_engine()


def section(title: str) -> None:
    st.html(f'<div class="section-header">{title}</div>')


def page_header(title: str, subtitle: str) -> None:
    st.html(f'<div class="page-title">{title}</div><div class="page-subtitle">{subtitle}</div>')


def styled_chart(fig, height: int = 340, config: dict | None = None) -> None:
    """Render a Plotly chart with consistent no-bar config."""
    apply_chart_style(fig, height=height)
    cfg = config or {"displayModeBar": False, "responsive": True}
    st.plotly_chart(fig, use_container_width=True, config=cfg)


def render_recommendations(engine, page: str) -> None:
    """Render the Management Recommendations panel at the bottom of a page."""
    recs = get_recommendations(engine, page=page)
    if recs:
        st.divider()
        section("🎯 Management Recommendations")
        st.html(recommendation_panel(recs, title=""))



# =============================================================================
# SIDEBAR — NAVIGATION & FILTERS
# =============================================================================

with st.sidebar:
    st.html(
        '<div style="text-align:center;padding:18px 0 10px;">'
        '<div style="font-size:34px;">📦</div>'
        '<div style="font-size:15px;font-weight:800;color:#e6edf3;margin-top:6px;letter-spacing:-0.3px;">Supply Chain</div>'
        '<div style="font-size:11px;color:#8b949e;font-weight:500;letter-spacing:0.5px;">FMCG · Analytics Dashboard</div>'
        '</div>'
    )
    st.divider()

    page = st.radio(
        "Navigation",
        options=[
            "📊  Overview",
            "📦  Inventory",
            "🛒  Procurement",
            "🤝  Suppliers",
            "🏭  Warehouses",
            "🔍  Analytics",
        ],
        label_visibility="collapsed",
    )
    st.divider()

    st.html(
        '<div style="font-size:11px;font-weight:700;color:#8b949e;text-transform:uppercase;'
        'letter-spacing:1px;margin-bottom:10px;">🔽 Filters</div>'
    )

    engine = get_engine()

    products_df    = load_table(engine, "products")
    suppliers_df   = load_table(engine, "suppliers")
    warehouses_df  = load_table(engine, "warehouses")
    orders_df      = load_table(engine, "orders")
    procurement_df = load_table(engine, "procurement")
    inventory_df   = load_table(engine, "inventory")

    orders_df["order_date"]  = pd.to_datetime(orders_df["order_date"], errors="coerce")
    procurement_df["po_date"] = pd.to_datetime(procurement_df["po_date"], errors="coerce")

    all_categories = get_filter_options(products_df, "category")
    all_suppliers  = get_filter_options(suppliers_df[suppliers_df["is_active"] == 1], "supplier_name")
    all_warehouses = get_filter_options(warehouses_df, "warehouse_name")

    sel_categories = st.multiselect("Category",   options=all_categories, placeholder="All Categories", key="fc")
    sel_suppliers  = st.multiselect("Supplier",   options=all_suppliers,  placeholder="All Suppliers",  key="fs")
    sel_warehouses = st.multiselect("Warehouse",  options=all_warehouses, placeholder="All Warehouses", key="fw")

    min_date  = orders_df["order_date"].min().date()
    max_date  = orders_df["order_date"].max().date()
    date_range = st.date_input("Date Range", value=(min_date, max_date), min_value=min_date, max_value=max_date, key="fd")
    start_date = pd.Timestamp(date_range[0]) if len(date_range) >= 1 else None
    end_date   = pd.Timestamp(date_range[1]) if len(date_range) >= 2 else None

    st.divider()
    # Data freshness indicator
    latest_order = orders_df["order_date"].max()
    st.html(
        f'<div style="font-size:10px;color:#484f58;text-align:center;line-height:1.6;">'
        f'Data through <span style="color:#8b949e;">{latest_order.strftime("%b %Y")}</span><br>'
        f'<span style="color:#00b4d8;font-weight:600;">● LIVE</span> · Auto-refresh every 5 min'
        f'</div>'
    )


# =============================================================================
# SHARED: Apply sidebar filters
# =============================================================================

def filtered_orders() -> pd.DataFrame:
    df = orders_df.copy()
    if sel_categories:
        pids = products_df[products_df["category"].isin(sel_categories)]["product_id"].tolist()
        df = df[df["product_id"].isin(pids)]
    if sel_suppliers:
        sids = suppliers_df[suppliers_df["supplier_name"].isin(sel_suppliers)]["supplier_id"].tolist()
        df = df[df["supplier_id"].isin(sids)]
    if sel_warehouses:
        wids = warehouses_df[warehouses_df["warehouse_name"].isin(sel_warehouses)]["warehouse_id"].tolist()
        df = df[df["warehouse_id"].isin(wids)]
    if start_date:
        df = df[df["order_date"] >= start_date]
    if end_date:
        df = df[df["order_date"] <= end_date]
    return df


def filtered_procurement() -> pd.DataFrame:
    df = procurement_df.copy()
    if sel_categories:
        pids = products_df[products_df["category"].isin(sel_categories)]["product_id"].tolist()
        df = df[df["product_id"].isin(pids)]
    if sel_suppliers:
        sids = suppliers_df[suppliers_df["supplier_name"].isin(sel_suppliers)]["supplier_id"].tolist()
        df = df[df["supplier_id"].isin(sids)]
    if sel_warehouses:
        wids = warehouses_df[warehouses_df["warehouse_name"].isin(sel_warehouses)]["warehouse_id"].tolist()
        df = df[df["warehouse_id"].isin(wids)]
    if start_date:
        df = df[df["po_date"] >= start_date]
    if end_date:
        df = df[df["po_date"] <= end_date]
    return df


def filtered_inventory() -> pd.DataFrame:
    df = inventory_df.copy()
    if sel_categories:
        pids = products_df[products_df["category"].isin(sel_categories)]["product_id"].tolist()
        df = df[df["product_id"].isin(pids)]
    if sel_warehouses:
        wids = warehouses_df[warehouses_df["warehouse_name"].isin(sel_warehouses)]["warehouse_id"].tolist()
        df = df[df["warehouse_id"].isin(wids)]
    return df


# =============================================================================
# PAGE 1 — OVERVIEW
# =============================================================================

if page == "📊  Overview":
    page_header(
        "📊 Executive Dashboard",
        "Supply chain performance summary · FMCG Operations · Updated automatically from latest data",
    )

    kpis   = load_kpis(engine)
    trends = get_kpi_trends(engine)
    f_ord  = filtered_orders()

    # ── Executive Summary ───────────────────────────────────────────────
    st.html(
        '<div class="exec-header">'
        '<div class="exec-title">🗂 Executive Summary</div>'
        '<div class="exec-subtitle">Auto-generated operational briefing · Key findings requiring management attention</div>'
        '</div>'
    )
    exec_items = get_executive_summary(engine)
    col_a, col_b = st.columns(2)
    for i, item in enumerate(exec_items):
        with (col_a if i % 2 == 0 else col_b):
            st.html(executive_summary_card(item))

    st.divider()

    # ── Enhanced KPI Cards Row 1 ────────────────────────────────────────
    section("Key Performance Indicators")

    rev_trend = trends.get("monthly_revenue", {})
    ord_trend = trends.get("monthly_orders", {})
    sp_trend  = trends.get("monthly_spend", {})
    lt_trend  = trends.get("lead_time", {})

    low_ct = kpis["low_stock_product_count"]
    ontime = kpis["on_time_delivery_pct"]

    # Status labels
    inv_status_label  = "Healthy" if low_ct < 10 else ("Warning" if low_ct < 30 else "Critical")
    inv_status_color  = C_GREEN if low_ct < 10 else (C_YELLOW if low_ct < 30 else C_RED)
    ot_status_label   = "On Target" if ontime >= 85 else ("Warning" if ontime >= 70 else "Below Target")
    ot_status_color   = C_GREEN if ontime >= 85 else (C_YELLOW if ontime >= 70 else C_RED)

    kpi_cols = st.columns(5)

    with kpi_cols[0]:
        st.html(enhanced_kpi_card(
            icon="💰", label="Inventory Value",
            value=fmt_currency(kpis["total_inventory_value_usd"]),
            context="Total value of goods held across all warehouses",
            delta_pct=0.0,
            status_label="Live", status_color=C_TEAL,
        ))

    with kpi_cols[1]:
        st.html(enhanced_kpi_card(
            icon="🛒", label="Procurement Spend",
            value=fmt_currency(kpis["total_procurement_cost_usd"]),
            context="Cumulative PO cost for all non-cancelled orders",
            delta_pct=sp_trend.get("delta_pct", 0.0),
            higher_is_better=False,
        ))

    with kpi_cols[2]:
        st.html(enhanced_kpi_card(
            icon="✅", label="Delivered Orders",
            value=fmt_number(kpis["total_delivered_orders"]),
            context="Successfully fulfilled customer orders to date",
            delta_pct=ord_trend.get("delta_pct", 0.0),
            higher_is_better=True,
        ))

    with kpi_cols[3]:
        st.html(enhanced_kpi_card(
            icon="⚠️", label="Low Stock SKUs",
            value=fmt_number(low_ct),
            context="Products below safety stock — immediate reorder needed",
            delta_pct=0.0,
            status_label=inv_status_label, status_color=inv_status_color,
        ))

    with kpi_cols[4]:
        st.html(enhanced_kpi_card(
            icon="🚚", label="On-Time Delivery",
            value=fmt_pct(ontime),
            context="% of POs received by committed delivery date",
            delta_pct=lt_trend.get("delta_pct", 0.0) * -1,  # lower lead time = better
            higher_is_better=True,
            status_label=ot_status_label, status_color=ot_status_color,
        ))

    st.html("<div style='height:14px'></div>")

    kpi_cols2 = st.columns(5)
    with kpi_cols2[0]:
        st.html(enhanced_kpi_card(
            icon="📦", label="Active SKUs",
            value=fmt_number(kpis["total_products"]),
            context="Distinct active product codes in the system",
        ))
    with kpi_cols2[1]:
        st.html(enhanced_kpi_card(
            icon="🏷️", label="Inventory Units",
            value=fmt_number(kpis["total_inventory_units"]),
            context="Total units on-hand across all warehouse locations",
        ))
    with kpi_cols2[2]:
        st.html(enhanced_kpi_card(
            icon="⏱️", label="Avg Lead Time",
            value=f"{kpis['avg_lead_time_days']:.1f}d",
            context="Mean supplier-to-warehouse delivery duration",
            delta_pct=lt_trend.get("delta_pct", 0.0),
            higher_is_better=False,
        ))
    with kpi_cols2[3]:
        st.html(enhanced_kpi_card(
            icon="🤝", label="Active Suppliers",
            value=fmt_number(kpis["active_supplier_count"]),
            context="Approved vendors in active sourcing network",
        ))
    with kpi_cols2[4]:
        st.html(enhanced_kpi_card(
            icon="🏭", label="Warehouses",
            value=fmt_number(kpis["active_warehouse_count"]),
            context="Operational distribution centres and regional hubs",
        ))

    st.divider()

    # ── Charts Row 1 ───────────────────────────────────────────────────
    col_l, col_r = st.columns([3, 2])

    with col_l:
        section("Monthly Order Revenue & Volume")
        if not f_ord.empty:
            monthly = (
                f_ord[f_ord["status"] != "Cancelled"]
                .assign(month=lambda x: x["order_date"].dt.to_period("M").astype(str))
                .groupby("month")
                .agg(revenue=("total_value_usd", "sum"), orders=("order_id", "count"))
                .reset_index().sort_values("month")
            )
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=monthly["month"], y=monthly["revenue"],
                mode="lines+markers", name="Revenue (USD)",
                line=dict(color=C_TEAL, width=2.5), marker=dict(size=5),
                fill="tozeroy", fillcolor="rgba(0,180,216,0.07)",
                hovertemplate="<b>%{x}</b><br>Revenue: $%{y:,.0f}<extra></extra>",
            ))
            fig.add_trace(go.Scatter(
                x=monthly["month"], y=monthly["orders"],
                mode="lines", name="Orders",
                line=dict(color=C_GREEN, width=1.8, dash="dot"), yaxis="y2",
                hovertemplate="<b>%{x}</b><br>Orders: %{y:,}<extra></extra>",
            ))
            apply_chart_style(fig, height=290)
            fig.update_layout(
                yaxis2=dict(overlaying="y", side="right", color=C_GREEN,
                            gridcolor="rgba(0,0,0,0)", showgrid=False),
                legend=dict(orientation="h", y=1.08, x=0),
            )
            styled_chart(fig, height=290)
            chart_caption(
                "Monthly order revenue with order volume overlay.",
                takeaway="Q4 seasonality visible — peak revenue Nov–Dec requires proactive inventory build-up."
            )

    with col_r:
        section("Order Status Distribution")
        status_data = get_orders_by_status(engine)
        if not status_data.empty:
            status_colors_list = [
                C_GREEN, C_TEAL, C_YELLOW, C_RED, "#ff9f43"
            ]
            fig = px.pie(
                status_data, names="status", values="count",
                color_discrete_sequence=status_colors_list, hole=0.58,
            )
            fig.update_traces(
                textposition="outside", textinfo="label+percent",
                textfont=dict(size=11, color=C_TEXT),
                hovertemplate="<b>%{label}</b><br>%{value:,} orders (%{percent})<extra></extra>",
            )
            apply_chart_style(fig, height=290)
            fig.update_layout(showlegend=False)
            styled_chart(fig, height=290)
            chart_caption("Distribution of all order statuses.")

    st.divider()

    # ── Charts Row 2 ───────────────────────────────────────────────────
    col_l2, col_r2 = st.columns([2, 3])

    with col_l2:
        section("Inventory Value by Category")
        cat_inv = get_inventory_by_category(engine)
        if not cat_inv.empty:
            if sel_categories:
                cat_inv = cat_inv[cat_inv["category"].isin(sel_categories)]
            fig = px.treemap(
                cat_inv, path=["category"], values="total_value_usd",
                color="total_value_usd",
                color_continuous_scale=[C_BLUE, C_TEAL, C_GREEN],
                hover_data={"product_count": True},
            )
            fig.update_traces(
                textinfo="label+value+percent root",
                textfont=dict(size=12, color="white"),
                hovertemplate=(
                    "<b>%{label}</b><br>"
                    "Value: $%{value:,.0f}<br>"
                    "Products: %{customdata[0]}<extra></extra>"
                ),
            )
            apply_chart_style(fig, height=310)
            fig.update_layout(coloraxis_showscale=False)
            styled_chart(fig, height=310)
            chart_caption("Working capital distribution across FMCG product categories.")

    with col_r2:
        section("Top 10 Revenue-Generating Products")
        top_prod = get_top_products_by_revenue(engine, n=10)
        if not top_prod.empty:
            if sel_categories:
                top_prod = top_prod[top_prod["category"].isin(sel_categories)]
            top10 = top_prod.head(10).sort_values("total_revenue_usd")
            fig = px.bar(
                top10, x="total_revenue_usd", y="product_name",
                orientation="h", color="category",
                color_discrete_sequence=get_chart_colors(6),
                labels={"total_revenue_usd": "Revenue (USD)", "product_name": ""},
                text="total_revenue_usd",
            )
            fig.update_traces(
                texttemplate="$%{text:,.0f}",
                textposition="outside",
                textfont=dict(size=10, color=C_MUTED),
                hovertemplate="<b>%{y}</b><br>Revenue: $%{x:,.0f}<extra></extra>",
            )
            apply_chart_style(fig, height=310)
            fig.update_layout(
                showlegend=True,
                legend=dict(orientation="h", y=1.08, x=0),
                xaxis=dict(showticklabels=False),
            )
            styled_chart(fig, height=310)
            chart_caption(
                "Delivered order revenue by product. Filters applied.",
                takeaway="Health & Nutrition dominates — ensure adequate safety stock for these high-revenue SKUs."
            )

    st.divider()

    # ── Critical Stock Alerts ──────────────────────────────────────────
    section("🚨 Critical Stock Alerts — Products Below Safety Level")
    low_stock = get_low_stock_products(engine, limit=10)
    if not low_stock.empty:
        top5 = low_stock.head(5)
        alert_cols = st.columns(min(len(top5), 5))
        for i, row in enumerate(top5.itertuples()):
            pct = min(row.stock_quantity / max(row.reorder_point, 1) * 100, 100)
            color = C_RED if row.stock_status == "Critical" else C_YELLOW
            with alert_cols[i]:
                st.html(
                    f'<div style="background:rgba(255,255,255,0.02);border:1px solid {color}33;'
                    f'border-top:3px solid {color};border-radius:10px;padding:14px 16px;">'
                    f'<div style="font-size:10px;color:{color};text-transform:uppercase;'
                    f'font-weight:700;letter-spacing:0.6px;margin-bottom:4px;">'
                    f'{row.stock_status} · {row.category}</div>'
                    f'<div style="font-size:13px;font-weight:600;color:{C_TEXT};'
                    f'line-height:1.3;margin-bottom:8px;">{row.product_name[:32]}</div>'
                    f'<div style="font-size:24px;font-weight:800;color:{color};">'
                    f'{row.stock_quantity:,}</div>'
                    f'<div style="font-size:11px;color:{C_MUTED};">'
                    f'units · need {row.reorder_point:,} (reorder pt)</div>'
                    f'<div style="margin-top:10px;background:#21262d;border-radius:4px;height:5px;">'
                    f'<div style="width:{pct:.0f}%;background:{color};'
                    f'height:5px;border-radius:4px;transition:width 0.5s;"></div></div>'
                    f'<div style="font-size:10px;color:{C_MUTED};margin-top:3px;">'
                    f'{pct:.0f}% of reorder point</div></div>'
                )

    # ── Management Recommendations ─────────────────────────────────────
    render_recommendations(engine, "overview")


# =============================================================================
# PAGE 2 — INVENTORY
# =============================================================================

elif page == "📦  Inventory":
    page_header(
        "📦 Inventory Management",
        "Stock levels, ABC classification, slow/fast-moving analysis, and replenishment signals",
    )

    f_inv = filtered_inventory()
    inv_display = f_inv.merge(
        products_df[["product_id", "product_name", "category", "subcategory", "unit_cost_usd", "reorder_point"]],
        on="product_id", how="left",
    ).merge(warehouses_df[["warehouse_id", "warehouse_name"]], on="warehouse_id", how="left")

    # ── KPI Row ────────────────────────────────────────────────────────
    total_inv  = f_inv["stock_quantity"].sum()
    total_val  = f_inv["inventory_value_usd"].sum() if "inventory_value_usd" in f_inv.columns else 0
    low_ct     = f_inv[f_inv["stock_status"].isin(["Low", "Critical"])]["product_id"].nunique()
    crit_ct    = f_inv[f_inv["stock_status"] == "Critical"]["product_id"].nunique()
    over_ct    = f_inv[f_inv["stock_status"] == "Overstock"]["product_id"].nunique()

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.html(enhanced_kpi_card(
            "📦", "Total Stock Units", fmt_number(total_inv),
            "Aggregate on-hand inventory units across selected locations",
        ))
    with c2:
        st.html(enhanced_kpi_card(
            "💰", "Inventory Value", fmt_currency(total_val),
            "Total working capital tied up in physical stock",
        ))
    with c3:
        st.html(enhanced_kpi_card(
            "🚨", "Critical SKUs", fmt_number(crit_ct),
            "Products with < 50% of safety stock — immediate action",
            status_label="Critical" if crit_ct > 0 else "Healthy",
            status_color=C_RED if crit_ct > 0 else C_GREEN,
        ))
    with c4:
        st.html(enhanced_kpi_card(
            "⚠️", "Low Stock SKUs", fmt_number(low_ct),
            "Products below reorder point requiring replenishment",
            status_label="Warning" if low_ct > 0 else "OK",
            status_color=C_YELLOW if low_ct > 0 else C_GREEN,
        ))
    with c5:
        st.html(enhanced_kpi_card(
            "📈", "Overstock SKUs", fmt_number(over_ct),
            "Excess stock > 3× reorder point — capital opportunity",
            status_label="Review" if over_ct > 20 else "Normal",
            status_color=C_YELLOW if over_ct > 20 else C_TEAL,
        ))

    st.divider()

    # ── Tabs: Stock Status | ABC | Slow-Fast Movers ────────────────────
    tab1, tab2, tab3, tab4 = st.tabs(
        ["📊 Stock Status", "🅰️ ABC Classification", "🐌 Slow Movers", "⚡ Fast Movers"]
    )

    with tab1:
        col1, col2 = st.columns([3, 2])
        with col1:
            section("Inventory Value by Warehouse × Category")
            heatmap_data = get_inventory_heatmap_data(engine)
            if not heatmap_data.empty:
                fig = px.imshow(
                    heatmap_data,
                    color_continuous_scale=["#0d1117", C_BLUE, C_TEAL, C_GREEN],
                    labels=dict(color="Value (USD)"), aspect="auto",
                )
                apply_chart_style(fig, height=320)
                fig.update_xaxes(tickangle=-30)
                fig.update_traces(
                    hovertemplate="<b>%{y}</b> × <b>%{x}</b><br>Value: $%{z:,.0f}<extra></extra>"
                )
                styled_chart(fig, height=320)
                chart_caption(
                    "Heatmap of inventory value (USD) by warehouse and product category.",
                    takeaway="Darker cells = higher value concentration. Diversify to reduce single-point risk."
                )

        with col2:
            section("Stock Status Distribution")
            status_dist = get_stock_status_distribution(engine)
            if not status_dist.empty:
                status_color_map = {
                    "Critical": C_RED, "Low": C_YELLOW,
                    "Normal": C_GREEN, "Overstock": C_TEAL,
                }
                fig = px.bar(
                    status_dist, x="stock_status", y="count",
                    color="stock_status",
                    color_discrete_map=status_color_map,
                    text="count",
                    labels={"count": "SKU Count", "stock_status": ""},
                )
                fig.update_traces(
                    texttemplate="%{text:,}", textposition="outside",
                    textfont=dict(size=11, color=C_TEXT),
                    hovertemplate="<b>%{x}</b><br>%{y:,} SKUs<extra></extra>",
                )
                apply_chart_style(fig, height=220)
                fig.update_layout(showlegend=False)
                styled_chart(fig, height=220)
                chart_caption("SKU count by stock health status.")

            section("Stock Quantity Distribution")
            if not f_inv.empty:
                fig2 = px.histogram(
                    f_inv, x="stock_quantity", nbins=30,
                    color_discrete_sequence=[C_TEAL],
                    labels={"stock_quantity": "Stock Units", "count": "# Products"},
                )
                apply_chart_style(fig2, height=200)
                fig2.update_traces(
                    marker_line_width=0, opacity=0.85,
                    hovertemplate="Stock: %{x}<br>Products: %{y}<extra></extra>",
                )
                fig2.add_vline(
                    x=f_inv["stock_quantity"].median(),
                    line_dash="dash", line_color=C_YELLOW,
                    annotation_text=f"Median: {f_inv['stock_quantity'].median():,.0f}",
                    annotation_font_color=C_YELLOW, annotation_font_size=10,
                )
                styled_chart(fig2, height=200)

        st.divider()

        # Overstocked Products Table
        section("⚠️ Top Overstocked Products (Capital at Risk)")
        overstock_df = get_overstock_products(engine, n=12)
        if not overstock_df.empty:
            if sel_categories:
                overstock_df = overstock_df[overstock_df["category"].isin(sel_categories)]
            overstock_df["inventory_value_usd"] = overstock_df["inventory_value_usd"].apply(lambda x: f"${x:,.0f}")
            overstock_df["stock_to_reorder_ratio"] = overstock_df["stock_to_reorder_ratio"].apply(lambda x: f"{x:.1f}×")
            overstock_df["reorder_point"] = overstock_df["reorder_point"].apply(lambda x: f"{x:,.0f}")
            st.dataframe(
                overstock_df.rename(columns={
                    "product_name": "Product", "category": "Category",
                    "total_stock": "Stock Units", "reorder_point": "Reorder Point",
                    "inventory_value_usd": "Inv. Value", "stock_to_reorder_ratio": "Stock/Reorder Ratio",
                }),
                use_container_width=True, hide_index=True,
            )
            chart_caption(
                "Products with stock significantly exceeding their reorder point.",
                takeaway="Pause purchase orders and consider promotional pricing to release capital."
            )

    with tab2:
        section("ABC Inventory Classification (Pareto Analysis)")
        abc_df = get_abc_classification(engine)
        if not abc_df.empty:
            if sel_categories:
                abc_df = abc_df[abc_df["category"].isin(sel_categories)]

            col_abc1, col_abc2 = st.columns([2, 3])

            with col_abc1:
                # Pie / donut of ABC class count and value
                abc_summary = (
                    abc_df.groupby("abc_class")
                    .agg(sku_count=("product_id", "count"), total_value=("total_value_usd", "sum"))
                    .reset_index()
                )
                fig = px.pie(
                    abc_summary, names="abc_class", values="total_value",
                    color="abc_class",
                    color_discrete_map={"A": C_GREEN, "B": C_TEAL, "C": C_MUTED},
                    hole=0.55,
                )
                fig.update_traces(
                    textinfo="label+percent",
                    textfont=dict(size=13, color="white"),
                    hovertemplate="<b>Class %{label}</b><br>Value: $%{value:,.0f}<br>%{percent}<extra></extra>",
                )
                apply_chart_style(fig, height=300)
                fig.update_layout(
                    annotations=[dict(
                        text="ABC<br>Value", x=0.5, y=0.5, font_size=13,
                        showarrow=False, font_color=C_TEXT,
                    )],
                    showlegend=True,
                    legend=dict(orientation="h", y=-0.1),
                )
                styled_chart(fig, height=300)

                # Summary table
                abc_summary["total_value"] = abc_summary["total_value"].apply(lambda x: f"${x:,.0f}")
                st.dataframe(
                    abc_summary.rename(columns={
                        "abc_class": "Class", "sku_count": "SKU Count", "total_value": "Total Value"
                    }),
                    use_container_width=True, hide_index=True,
                )

            with col_abc2:
                # Cumulative Pareto curve
                abc_sorted = abc_df.sort_values("total_value_usd", ascending=False).reset_index(drop=True)
                abc_sorted["sku_rank"] = range(1, len(abc_sorted) + 1)

                fig2 = go.Figure()
                abc_color_map = {"A": C_GREEN, "B": C_TEAL, "C": C_MUTED}
                for cls in ["A", "B", "C"]:
                    sub = abc_sorted[abc_sorted["abc_class"] == cls]
                    fig2.add_trace(go.Bar(
                        x=sub["sku_rank"], y=sub["value_share_pct"],
                        name=f"Class {cls}", marker_color=abc_color_map[cls], opacity=0.85,
                        hovertemplate="<b>%{customdata}</b><br>Value Share: %{y:.2f}%<extra></extra>",
                        customdata=sub["product_name"].str[:25],
                    ))
                fig2.add_trace(go.Scatter(
                    x=abc_sorted["sku_rank"], y=abc_sorted["cumulative_pct"],
                    mode="lines", name="Cumulative %",
                    line=dict(color=C_YELLOW, width=2),
                    yaxis="y2",
                    hovertemplate="SKU #%{x}: Cumulative %{y:.1f}%<extra></extra>",
                ))
                apply_chart_style(fig2, height=340)
                fig2.update_layout(
                    yaxis2=dict(overlaying="y", side="right", color=C_YELLOW,
                                gridcolor="rgba(0,0,0,0)", range=[0, 110], ticksuffix="%"),
                    yaxis=dict(title="Value Share (%)"),
                    legend=dict(orientation="h", y=1.08),
                    barmode="stack",
                )
                styled_chart(fig2, height=340)
                chart_caption(
                    "Pareto chart: Class A (~20% SKUs) drives ~80% of inventory value.",
                    takeaway="Focus procurement, quality control, and safety stock optimization on Class A products."
                )

        st.divider()
        section("ABC Product Detail Table")
        if not abc_df.empty:
            tbl = abc_df.head(30).copy()
            tbl["total_value_usd"] = tbl["total_value_usd"].apply(lambda x: f"${x:,.0f}")
            tbl["value_share_pct"] = tbl["value_share_pct"].apply(lambda x: f"{x:.2f}%")
            tbl["cumulative_pct"]  = tbl["cumulative_pct"].apply(lambda x: f"{x:.1f}%")
            st.dataframe(
                tbl[["product_name", "category", "abc_class", "total_value_usd", "value_share_pct", "cumulative_pct"]]
                .rename(columns={
                    "product_name": "Product", "category": "Category",
                    "abc_class": "Class", "total_value_usd": "Inv. Value",
                    "value_share_pct": "Value Share", "cumulative_pct": "Cumulative %",
                }),
                use_container_width=True, hide_index=True,
            )

    with tab3:
        section("🐌 Slow-Moving Inventory — Capital at Risk")
        slow_df = get_slow_moving_products(engine, n=15)
        if sel_categories and not slow_df.empty:
            slow_df = slow_df[slow_df["category"].isin(sel_categories)]
        if not slow_df.empty:
            col_s1, col_s2 = st.columns([3, 2])
            with col_s1:
                fig = px.scatter(
                    slow_df,
                    x="units_sold_ytd", y="inventory_value_usd",
                    size="total_stock", color="category",
                    hover_name="product_name",
                    color_discrete_sequence=get_chart_colors(6),
                    labels={
                        "units_sold_ytd": "Units Sold (YTD)",
                        "inventory_value_usd": "Inventory Value (USD)",
                    },
                    size_max=30,
                )
                apply_chart_style(fig, height=340)
                styled_chart(fig, height=340)
                chart_caption(
                    "Products with high inventory value but low sales velocity.",
                    takeaway="Top-right quadrant = high risk. Consider markdown or liquidation."
                )
            with col_s2:
                display = slow_df[["product_name", "category", "inventory_value_usd",
                                   "units_sold_ytd", "stock_to_sales_ratio"]].copy()
                display["inventory_value_usd"] = display["inventory_value_usd"].apply(lambda x: f"${x:,.0f}")
                display["stock_to_sales_ratio"] = display["stock_to_sales_ratio"].apply(lambda x: f"{x:.1f}×")
                st.dataframe(
                    display.rename(columns={
                        "product_name": "Product", "category": "Category",
                        "inventory_value_usd": "Inv. Value", "units_sold_ytd": "Units Sold",
                        "stock_to_sales_ratio": "Stock/Sales Ratio",
                    }),
                    use_container_width=True, hide_index=True,
                )
        else:
            st.info("No slow-moving products detected with current filters.")

    with tab4:
        section("⚡ Fast-Moving Inventory — Stockout Risk")
        fast_df = get_fast_moving_products(engine, n=15)
        if sel_categories and not fast_df.empty:
            fast_df = fast_df[fast_df["category"].isin(sel_categories)]
        if not fast_df.empty:
            col_f1, col_f2 = st.columns([3, 2])
            with col_f1:
                fig = px.bar(
                    fast_df.sort_values("order_count").tail(12),
                    x="order_count", y="product_name",
                    orientation="h", color="category",
                    color_discrete_sequence=get_chart_colors(6),
                    labels={"order_count": "Order Count (Delivered)", "product_name": ""},
                    text="order_count",
                )
                fig.update_traces(
                    texttemplate="%{text:,}", textposition="outside",
                    textfont=dict(size=10),
                )
                apply_chart_style(fig, height=340)
                styled_chart(fig, height=340)
                chart_caption(
                    "Top products by order frequency — highest stockout risk.",
                    takeaway="Ensure Class A fast movers maintain at least 30-day safety stock."
                )
            with col_f2:
                display = fast_df[["product_name", "category", "order_count",
                                   "units_sold", "revenue_usd", "current_stock"]].copy()
                display["revenue_usd"] = display["revenue_usd"].apply(lambda x: f"${x:,.0f}")
                display["current_stock"] = display["current_stock"].apply(fmt_number)
                st.dataframe(
                    display.rename(columns={
                        "product_name": "Product", "category": "Category",
                        "order_count": "Orders", "units_sold": "Units Sold",
                        "revenue_usd": "Revenue", "current_stock": "Current Stock",
                    }),
                    use_container_width=True, hide_index=True,
                )
        else:
            st.info("No fast-moving products found with current filters.")

    render_recommendations(engine, "inventory")


# =============================================================================
# PAGE 3 — PROCUREMENT
# =============================================================================

elif page == "🛒  Procurement":
    page_header(
        "🛒 Procurement Analytics",
        "Purchase order trends, spend analysis, lead time performance, and supplier contribution",
    )

    f_proc = filtered_procurement()

    # ── KPI Row ────────────────────────────────────────────────────────
    total_cost = f_proc["total_cost_usd"].sum()
    total_pos  = len(f_proc)
    avg_lt     = f_proc["actual_lead_time_days"].mean() if not f_proc.empty else 0
    ontime_rate = f_proc["is_on_time"].mean() * 100 if not f_proc.empty else 0
    avg_fill   = f_proc["fill_rate_pct"].mean() if not f_proc.empty else 0
    cancelled  = (f_proc["po_status"] == "Cancelled").sum()

    lt_status_color = C_GREEN if avg_lt < 20 else (C_YELLOW if avg_lt < 30 else C_RED)
    lt_status_label = "Optimal" if avg_lt < 20 else ("Warning" if avg_lt < 30 else "High"  )
    ot_status_color = C_GREEN if ontime_rate >= 85 else (C_YELLOW if ontime_rate >= 70 else C_RED)
    ot_status_label = "On Target" if ontime_rate >= 85 else ("Warning" if ontime_rate >= 70 else "Below Target")

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        st.html(enhanced_kpi_card("💸", "Total Spend", fmt_currency(total_cost),
            "Cumulative PO value (excl. cancelled)"))
    with c2:
        st.html(enhanced_kpi_card("📋", "Total POs", fmt_number(total_pos),
            "Purchase orders in selected date range"))
    with c3:
        st.html(enhanced_kpi_card("⏱️", "Avg Lead Time", f"{avg_lt:.1f}d",
            "Mean actual days from PO to receipt",
            status_label=lt_status_label, status_color=lt_status_color,
        ))
    with c4:
        st.html(enhanced_kpi_card("✅", "On-Time Rate", fmt_pct(ontime_rate),
            "% POs received by committed delivery date",
            status_label=ot_status_label, status_color=ot_status_color,
        ))
    with c5:
        st.html(enhanced_kpi_card("📦", "Avg Fill Rate", fmt_pct(avg_fill),
            "% of ordered quantity actually received"))
    with c6:
        st.html(enhanced_kpi_card("❌", "Cancelled POs", fmt_number(cancelled),
            "Cancelled orders — review supplier reliability",
            status_label="High" if cancelled > total_pos * 0.1 else "Normal",
            status_color=C_RED if cancelled > total_pos * 0.1 else C_GREEN,
        ))

    st.divider()

    # ── Row 1: Monthly spend + Category pie ────────────────────────────
    col1, col2 = st.columns([3, 2])

    with col1:
        section("Monthly Procurement Spend with 3-Month Moving Average")
        if not f_proc.empty:
            f_proc_dated = f_proc.copy()
            f_proc_dated["po_date"] = pd.to_datetime(f_proc_dated["po_date"], errors="coerce")
            monthly = (
                f_proc_dated[f_proc_dated["po_status"] != "Cancelled"]
                .assign(month=lambda x: x["po_date"].dt.to_period("M").astype(str))
                .groupby("month")
                .agg(spend=("total_cost_usd", "sum"), pos=("po_id", "count"))
                .reset_index().sort_values("month")
            )
            monthly["ma3"] = monthly["spend"].rolling(3, min_periods=1).mean()

            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=monthly["month"], y=monthly["spend"],
                name="Monthly Spend", marker_color=C_TEAL, opacity=0.75,
                hovertemplate="<b>%{x}</b><br>Spend: $%{y:,.0f}<extra></extra>",
            ))
            fig.add_trace(go.Scatter(
                x=monthly["month"], y=monthly["ma3"],
                name="3M Moving Avg", line=dict(color=C_YELLOW, width=2, dash="dot"),
                mode="lines",
                hovertemplate="<b>%{x}</b><br>3M Avg: $%{y:,.0f}<extra></extra>",
            ))
            apply_chart_style(fig, height=310)
            fig.update_layout(legend=dict(orientation="h", y=1.08))
            styled_chart(fig, height=310)
            chart_caption(
                "Month-by-month procurement spend with smoothed 3-month trend line.",
                takeaway="Spikes indicate bulk purchasing or seasonal build-up. Align PO timing with demand forecasts."
            )

    with col2:
        section("Spend Distribution by Category")
        proc_cat = get_procurement_by_category(engine)
        if not proc_cat.empty:
            if sel_categories:
                proc_cat = proc_cat[proc_cat["category"].isin(sel_categories)]
            fig = px.pie(
                proc_cat, names="category", values="total_cost_usd",
                color_discrete_sequence=get_chart_colors(6), hole=0.5,
            )
            fig.update_traces(
                textposition="outside", textinfo="label+percent",
                textfont=dict(size=11),
                hovertemplate="<b>%{label}</b><br>$%{value:,.0f} (%{percent})<extra></extra>",
            )
            apply_chart_style(fig, height=310)
            fig.update_layout(showlegend=False)
            styled_chart(fig, height=310)
            chart_caption("Category share of total procurement spend.")

    st.divider()

    # ── Row 2: Lead time dist + Supplier comparison ────────────────────
    col3, col4 = st.columns(2)

    with col3:
        section("Lead Time Distribution")
        lt_data = get_lead_time_distribution(engine)
        if not lt_data.empty:
            avg_lt_val = lt_data["actual_lead_time_days"].mean()
            fig = px.histogram(
                lt_data, x="actual_lead_time_days", nbins=25,
                color_discrete_sequence=[C_TEAL],
                labels={"actual_lead_time_days": "Lead Time (Days)", "count": "PO Count"},
            )
            fig.update_traces(opacity=0.85,
                hovertemplate="Lead Time: %{x}d<br>POs: %{y}<extra></extra>")
            fig.add_vline(
                x=avg_lt_val, line_dash="dash", line_color=C_YELLOW,
                annotation_text=f"Avg: {avg_lt_val:.1f}d",
                annotation_font_color=C_YELLOW, annotation_font_size=11,
            )
            fig.add_vline(
                x=lt_data["actual_lead_time_days"].quantile(0.9),
                line_dash="dot", line_color=C_RED,
                annotation_text=f"P90: {lt_data['actual_lead_time_days'].quantile(0.9):.0f}d",
                annotation_font_color=C_RED, annotation_font_size=10,
            )
            apply_chart_style(fig, height=310)
            styled_chart(fig, height=310)
            chart_caption(
                "Frequency distribution of actual procurement lead times.",
                takeaway="P90 line shows worst-case planning horizon for safety stock calculations."
            )

    with col4:
        section("Expected vs Actual Lead Time by Supplier")
        lt_comp = get_supplier_lead_time_comparison(engine)
        if not lt_comp.empty:
            if sel_suppliers:
                lt_comp = lt_comp[lt_comp["supplier_name"].isin(sel_suppliers)]
            lt_comp = lt_comp.sort_values("actual_avg_lead_time", ascending=True)
            fig = go.Figure()
            fig.add_trace(go.Bar(
                y=lt_comp["supplier_name"].str[:22], x=lt_comp["master_lead_time"],
                name="Contracted Lead Time", orientation="h",
                marker_color="rgba(0,180,216,0.3)",
                hovertemplate="<b>%{y}</b><br>Contracted: %{x}d<extra></extra>",
            ))
            fig.add_trace(go.Bar(
                y=lt_comp["supplier_name"].str[:22], x=lt_comp["actual_avg_lead_time"],
                name="Actual (Avg)", orientation="h",
                marker_color=C_TEAL,
                hovertemplate="<b>%{y}</b><br>Actual Avg: %{x}d<extra></extra>",
            ))
            apply_chart_style(fig, height=310)
            fig.update_layout(barmode="group", legend=dict(orientation="h", y=1.08))
            styled_chart(fig, height=310)
            chart_caption(
                "Bars above the contracted line indicate SLA breach. Gaps signal renegotiation opportunities.",
                takeaway="Suppliers exceeding contracted lead time should be escalated to procurement review."
            )

    st.divider()

    # ── Procurement Category Table ─────────────────────────────────────
    section("Procurement Summary by Category")
    proc_cat2 = get_procurement_by_category(engine)
    if not proc_cat2.empty:
        proc_cat2["total_cost_usd"] = proc_cat2["total_cost_usd"].apply(lambda x: f"${x:,.0f}")
        proc_cat2["avg_lead_time"]  = proc_cat2["avg_lead_time"].apply(lambda x: f"{x:.1f}d")
        st.dataframe(
            proc_cat2.rename(columns={
                "category": "Category", "po_count": "PO Count",
                "total_cost_usd": "Total Spend", "avg_lead_time": "Avg Lead Time",
            }),
            use_container_width=True, hide_index=True,
        )

    render_recommendations(engine, "procurement")


# =============================================================================
# PAGE 4 — SUPPLIERS
# =============================================================================

elif page == "🤝  Suppliers":
    page_header(
        "🤝 Supplier Performance",
        "Reliability scoring, lead time comparison, spend concentration, and performance ranking",
    )

    sup_perf = get_supplier_performance(engine)
    if sel_suppliers:
        sup_perf = sup_perf[sup_perf["supplier_name"].isin(sel_suppliers)]

    # ── KPI Row ────────────────────────────────────────────────────────
    if not sup_perf.empty:
        excellent = (sup_perf["performance_tier"] == "Excellent").sum()
        poor_fair = sup_perf["performance_tier"].isin(["Poor", "Fair"]).sum()
        c1, c2, c3, c4, c5 = st.columns(5)
        with c1:
            st.html(enhanced_kpi_card("🤝", "Active Suppliers", fmt_number(len(sup_perf)),
                "Distinct approved vendors with active PO history"))
        with c2:
            avg_ot = sup_perf["actual_ontime_pct"].mean()
            st.html(enhanced_kpi_card("✅", "Avg On-Time Rate", fmt_pct(avg_ot),
                "Mean on-time delivery across all suppliers",
                status_label="Healthy" if avg_ot >= 85 else "Below Target",
                status_color=C_GREEN if avg_ot >= 85 else C_RED,
            ))
        with c3:
            st.html(enhanced_kpi_card("⏱️", "Avg Lead Time", f"{sup_perf['actual_avg_lead_time'].mean():.1f}d",
                "Mean supplier-to-warehouse delivery time"))
        with c4:
            st.html(enhanced_kpi_card("🏆", "Excellent Suppliers", fmt_number(excellent),
                "Suppliers achieving top-tier performance score",
                status_label="Strong" if excellent >= 3 else "Needs Attention",
                status_color=C_GREEN if excellent >= 3 else C_YELLOW,
            ))
        with c5:
            st.html(enhanced_kpi_card("⚠️", "At-Risk Suppliers", fmt_number(poor_fair),
                "Poor or Fair performers requiring improvement plan",
                status_label="Critical" if poor_fair > 3 else "Monitor",
                status_color=C_RED if poor_fair > 3 else C_YELLOW,
            ))

    st.divider()

    col1, col2 = st.columns([3, 2])

    with col1:
        section("Lead Time vs Defect Rate — Supplier Risk Matrix")
        if not sup_perf.empty:
            avg_lt_val  = sup_perf["actual_avg_lead_time"].mean()
            avg_def_val = sup_perf["defect_rate_pct"].mean()
            fig = px.scatter(
                sup_perf,
                x="actual_avg_lead_time", y="defect_rate_pct",
                size="total_spend_usd", color="performance_tier",
                hover_name="supplier_name",
                color_discrete_map={
                    "Excellent": C_GREEN, "Good": C_TEAL,
                    "Fair": C_YELLOW, "Poor": C_RED,
                },
                labels={
                    "actual_avg_lead_time": "Avg Lead Time (Days)",
                    "defect_rate_pct": "Defect Rate (%)",
                },
                size_max=45,
            )
            # Quadrant reference lines
            fig.add_hline(y=avg_def_val, line_dash="dot",
                          line_color="rgba(255,255,255,0.15)",
                          annotation_text=f"Avg defect: {avg_def_val:.1f}%",
                          annotation_font_color=C_MUTED, annotation_font_size=10)
            fig.add_vline(x=avg_lt_val, line_dash="dot",
                          line_color="rgba(255,255,255,0.15)",
                          annotation_text=f"Avg LT: {avg_lt_val:.1f}d",
                          annotation_font_color=C_MUTED, annotation_font_size=10)
            apply_chart_style(fig, height=380)
            fig.update_layout(legend=dict(orientation="h", y=1.08))
            styled_chart(fig, height=380)
            chart_caption(
                "Bubble size = procurement spend. Bottom-left quadrant = best performance.",
                takeaway="Suppliers in top-right (high lead time + high defect rate) are highest operational risk."
            )

    with col2:
        section("Supplier Tier Distribution")
        if not sup_perf.empty:
            tier_counts = sup_perf["performance_tier"].value_counts().reset_index()
            tier_counts.columns = ["tier", "count"]
            tier_order = ["Excellent", "Good", "Fair", "Poor"]
            tier_counts["tier"] = pd.Categorical(tier_counts["tier"], categories=tier_order, ordered=True)
            tier_counts = tier_counts.sort_values("tier")

            fig = px.bar(
                tier_counts, x="tier", y="count",
                color="tier",
                color_discrete_map={"Excellent": C_GREEN, "Good": C_TEAL,
                                    "Fair": C_YELLOW, "Poor": C_RED},
                labels={"count": "Supplier Count", "tier": ""},
                text="count",
            )
            fig.update_traces(textposition="outside", textfont=dict(size=11, color=C_TEXT))
            apply_chart_style(fig, height=240)
            fig.update_layout(showlegend=False)
            styled_chart(fig, height=240)
            chart_caption("Suppliers classified by composite performance score.")

        section("Spend Concentration by Country")
        if not sup_perf.empty:
            country_spend = (
                sup_perf.groupby("country")["total_spend_usd"]
                .sum().reset_index()
                .sort_values("total_spend_usd").tail(8)
            )
            fig2 = px.bar(
                country_spend, x="total_spend_usd", y="country",
                orientation="h",
                color="total_spend_usd",
                color_continuous_scale=[C_BLUE, C_TEAL, C_GREEN],
                labels={"total_spend_usd": "Total Spend (USD)", "country": ""},
                text="total_spend_usd",
            )
            fig2.update_traces(
                texttemplate="$%{text:,.0f}", textposition="outside",
                textfont=dict(size=9),
            )
            apply_chart_style(fig2, height=260)
            fig2.update_layout(coloraxis_showscale=False)
            styled_chart(fig2, height=260)
            chart_caption("Geographic spend distribution — informs sourcing diversification strategy.")

    st.divider()

    # ── Supplier Ranking Table ─────────────────────────────────────────
    section("Supplier Scorecard — Full Ranking")
    if not sup_perf.empty:
        # Compute a simple reliability score: (ontime_pct * 0.5) + (fill_rate * 0.3) + ((100 - defect*10) * 0.2)
        sup_perf["reliability_score"] = (
            sup_perf["actual_ontime_pct"] * 0.5
            + sup_perf["avg_fill_rate_pct"] * 0.3
            + (100 - sup_perf["defect_rate_pct"] * 10).clip(0, 100) * 0.2
        ).round(1)

        tbl = sup_perf.sort_values("reliability_score", ascending=False)[[
            "supplier_name", "country", "performance_tier", "total_pos",
            "actual_avg_lead_time", "actual_ontime_pct",
            "avg_fill_rate_pct", "defect_rate_pct",
            "total_spend_usd", "reliability_score",
        ]].copy()
        tbl["total_spend_usd"]      = tbl["total_spend_usd"].apply(lambda x: f"${x:,.0f}")
        tbl["actual_avg_lead_time"] = tbl["actual_avg_lead_time"].apply(lambda x: f"{x:.1f}d")
        tbl["actual_ontime_pct"]    = tbl["actual_ontime_pct"].apply(lambda x: f"{x:.1f}%")
        tbl["avg_fill_rate_pct"]    = tbl["avg_fill_rate_pct"].apply(lambda x: f"{x:.1f}%")
        tbl["defect_rate_pct"]      = tbl["defect_rate_pct"].apply(lambda x: f"{x:.2f}%")
        tbl["reliability_score"]    = tbl["reliability_score"].apply(lambda x: f"{x:.1f}")
        st.dataframe(
            tbl.rename(columns={
                "supplier_name": "Supplier", "country": "Country",
                "performance_tier": "Tier", "total_pos": "Total POs",
                "actual_avg_lead_time": "Lead Time", "actual_ontime_pct": "On-Time %",
                "avg_fill_rate_pct": "Fill Rate", "defect_rate_pct": "Defect Rate",
                "total_spend_usd": "Total Spend", "reliability_score": "Reliability Score",
            }),
            use_container_width=True, hide_index=True,
        )
        chart_caption(
            "Reliability Score = 50% on-time weight + 30% fill rate + 20% quality.",
            takeaway="Use this table to prioritize supplier reviews. Score < 70 warrants a formal performance improvement plan."
        )

    render_recommendations(engine, "suppliers")


# =============================================================================
# PAGE 5 — WAREHOUSES
# =============================================================================

elif page == "🏭  Warehouses":
    page_header(
        "🏭 Warehouse Operations",
        "Capacity utilization, inventory distribution, cost efficiency, and stock balance by facility",
    )

    wh_util = get_warehouse_utilization(engine)
    if sel_warehouses:
        wh_util = wh_util[wh_util["warehouse_name"].isin(sel_warehouses)]

    # ── KPI Row ────────────────────────────────────────────────────────
    if not wh_util.empty:
        avg_util = wh_util["current_utilization_pct"].mean()
        high_util = (wh_util["current_utilization_pct"] > 85).sum()
        c1, c2, c3, c4, c5 = st.columns(5)
        with c1:
            st.html(enhanced_kpi_card("🏭", "Warehouses", fmt_number(len(wh_util)),
                "Active distribution facilities"))
        with c2:
            st.html(enhanced_kpi_card("📦", "Total Capacity", fmt_number(wh_util["capacity_units"].sum()),
                "Combined storage capacity (units)"))
        with c3:
            st.html(enhanced_kpi_card("📊", "Avg Utilization", fmt_pct(avg_util),
                "Network-wide average capacity utilization",
                status_label="Optimal" if avg_util < 80 else ("Warning" if avg_util < 90 else "Critical"),
                status_color=C_GREEN if avg_util < 80 else (C_YELLOW if avg_util < 90 else C_RED),
            ))
        with c4:
            st.html(enhanced_kpi_card("⚠️", "Near Capacity", fmt_number(high_util),
                "Facilities above 85% threshold",
                status_label="Action Needed" if high_util > 0 else "All Clear",
                status_color=C_RED if high_util > 0 else C_GREEN,
            ))
        with c5:
            st.html(enhanced_kpi_card("💰", "Monthly Op Cost", fmt_currency(wh_util["operating_cost_usd_month"].sum()),
                "Total facility operating cost per month"))

    st.divider()

    col1, col2 = st.columns([2, 3])

    with col1:
        section("Capacity Utilization by Facility")
        if not wh_util.empty:
            util_color_map = {
                "Critical": C_RED, "High": C_YELLOW,
                "Moderate": C_TEAL, "Low": C_GREEN,
            }
            wh_sorted = wh_util.sort_values("current_utilization_pct", ascending=True)
            bar_colors = [util_color_map.get(s, C_TEAL) for s in wh_sorted["utilization_status"]]

            fig = go.Figure(go.Bar(
                y=wh_sorted["warehouse_name"].str.replace(" Distribution Center", "").str.replace(" Regional Hub", ""),
                x=wh_sorted["current_utilization_pct"],
                orientation="h",
                marker_color=bar_colors,
                text=wh_sorted["current_utilization_pct"].apply(lambda x: f"{x:.1f}%"),
                textposition="outside",
                textfont=dict(color=C_TEXT, size=11),
                hovertemplate="<b>%{y}</b><br>Utilization: %{x:.1f}%<extra></extra>",
            ))
            fig.add_vline(x=85, line_dash="dash", line_color=C_RED,
                          annotation_text="85% Critical", annotation_font_color=C_RED,
                          annotation_font_size=10)
            fig.add_vline(x=70, line_dash="dot", line_color=C_YELLOW,
                          annotation_text="70% Target", annotation_font_color=C_YELLOW,
                          annotation_font_size=10)
            apply_chart_style(fig, height=360)
            fig.update_xaxes(range=[0, 115])
            styled_chart(fig, height=360)
            chart_caption(
                "Utilization vs critical (85%) and optimal (70%) thresholds.",
                takeaway="Facilities above 85% require immediate redistribution planning to prevent operational disruption."
            )

    with col2:
        section("Inventory Value by Warehouse & Category")
        wh_cat = get_warehouse_category_breakdown(engine)
        if not wh_cat.empty:
            if sel_warehouses:
                wh_cat = wh_cat[wh_cat["warehouse_name"].isin(sel_warehouses)]
            if sel_categories:
                wh_cat = wh_cat[wh_cat["category"].isin(sel_categories)]
            fig = px.treemap(
                wh_cat, path=["warehouse_name", "category"],
                values="inventory_value_usd",
                color="inventory_value_usd",
                color_continuous_scale=[C_BLUE, C_TEAL, C_GREEN],
            )
            fig.update_traces(
                textinfo="label+percent parent",
                textfont=dict(size=11, color="white"),
                hovertemplate="<b>%{label}</b><br>$%{value:,.0f}<extra></extra>",
            )
            apply_chart_style(fig, height=360)
            fig.update_layout(coloraxis_showscale=False)
            styled_chart(fig, height=360)
            chart_caption("Nested view: outer layer = facility, inner = category. Size = inventory value.")

    st.divider()

    col3, col4 = st.columns(2)

    with col3:
        section("Operating Cost vs Inventory Value")
        if not wh_util.empty:
            fig = px.scatter(
                wh_util,
                x="operating_cost_usd_month", y="total_inventory_value",
                size="current_utilization_pct", color="utilization_status",
                hover_name="warehouse_name",
                color_discrete_map={
                    "Critical": C_RED, "High": C_YELLOW,
                    "Moderate": C_TEAL, "Low": C_GREEN,
                },
                labels={
                    "operating_cost_usd_month": "Monthly Op Cost (USD)",
                    "total_inventory_value": "Inventory Value (USD)",
                },
                size_max=40,
            )
            apply_chart_style(fig, height=310)
            fig.update_layout(legend=dict(orientation="h", y=1.08))
            styled_chart(fig, height=310)
            chart_caption(
                "Cost efficiency: facilities toward top-left (high value, low cost) are most efficient.",
                takeaway="Investigate facilities in bottom-right — high cost relative to inventory value stored."
            )

    with col4:
        section("Stock Units per Facility")
        if not wh_util.empty:
            fig = px.bar(
                wh_util.sort_values("total_stock_units"),
                x="total_stock_units", y="warehouse_name", orientation="h",
                color="utilization_status",
                color_discrete_map={
                    "Critical": C_RED, "High": C_YELLOW,
                    "Moderate": C_TEAL, "Low": C_GREEN,
                },
                labels={"total_stock_units": "Stock Units", "warehouse_name": ""},
                text="total_stock_units",
            )
            fig.update_traces(
                texttemplate="%{text:,}", textposition="outside",
                textfont=dict(size=10),
            )
            apply_chart_style(fig, height=310)
            fig.update_layout(showlegend=True, legend=dict(orientation="h", y=1.08))
            styled_chart(fig, height=310)
            chart_caption("Total physical units stored per warehouse location.")

    st.divider()

    section("Warehouse Summary Table")
    if not wh_util.empty:
        tbl = wh_util[[
            "warehouse_name", "city", "region",
            "capacity_units", "current_utilization_pct", "utilization_status",
            "product_count", "total_stock_units",
            "total_inventory_value", "operating_cost_usd_month",
        ]].copy()
        tbl["current_utilization_pct"]  = tbl["current_utilization_pct"].apply(lambda x: f"{x:.1f}%")
        tbl["total_inventory_value"]    = tbl["total_inventory_value"].apply(lambda x: f"${x:,.0f}")
        tbl["operating_cost_usd_month"] = tbl["operating_cost_usd_month"].apply(lambda x: f"${x:,.0f}/mo")
        tbl["capacity_units"]           = tbl["capacity_units"].apply(fmt_number)
        tbl["total_stock_units"]        = tbl["total_stock_units"].apply(fmt_number)
        st.dataframe(
            tbl.rename(columns={
                "warehouse_name": "Warehouse", "city": "City", "region": "Region",
                "capacity_units": "Capacity", "current_utilization_pct": "Utilization",
                "utilization_status": "Status", "product_count": "Products",
                "total_stock_units": "Stock Units", "total_inventory_value": "Inv. Value",
                "operating_cost_usd_month": "Monthly Cost",
            }),
            use_container_width=True, hide_index=True,
        )

    render_recommendations(engine, "warehouses")


# =============================================================================
# PAGE 6 — ANALYTICS
# =============================================================================

elif page == "🔍  Analytics":
    page_header(
        "🔍 Business Analytics & Insights",
        "Auto-generated findings, trend analysis, seasonality, and data export",
    )

    # ── Auto Insights ──────────────────────────────────────────────────
    section("🧠 Auto-Generated Business Intelligence")
    st.html(
        '<div style="font-size:12px;color:#8b949e;margin-bottom:16px;">'
        'All insights are computed directly from latest operational data. '
        'Refresh the page to update after new data loads.'
        '</div>'
    )
    insights = generate_business_insights(engine)
    col_a, col_b = st.columns(2)
    for i, ins in enumerate(insights):
        with (col_a if i % 2 == 0 else col_b):
            st.html(insight_card_html(ins))

    st.divider()

    # ── Dual-axis trend ────────────────────────────────────────────────
    section("📈 Order Volume & Revenue Trend (Monthly)")
    f_orders_trend = filtered_orders()
    if not f_orders_trend.empty:
        trend = (
            f_orders_trend[f_orders_trend["status"] != "Cancelled"]
            .assign(month=lambda x: x["order_date"].dt.to_period("M").astype(str))
            .groupby("month")
            .agg(
                orders=("order_id", "count"),
                revenue=("total_value_usd", "sum"),
                units=("quantity", "sum"),
            )
            .reset_index().sort_values("month")
        )
        trend["revenue_ma3"] = trend["revenue"].rolling(3, min_periods=1).mean()

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=trend["month"], y=trend["orders"],
            name="Order Count", marker_color=f"rgba(0,180,216,0.55)",
            yaxis="y",
            hovertemplate="<b>%{x}</b><br>Orders: %{y:,}<extra></extra>",
        ))
        fig.add_trace(go.Scatter(
            x=trend["month"], y=trend["revenue"],
            name="Revenue (USD)", line=dict(color=C_GREEN, width=2.5),
            mode="lines+markers", yaxis="y2",
            hovertemplate="<b>%{x}</b><br>Revenue: $%{y:,.0f}<extra></extra>",
        ))
        fig.add_trace(go.Scatter(
            x=trend["month"], y=trend["revenue_ma3"],
            name="Revenue 3M MA", line=dict(color=C_YELLOW, width=1.8, dash="dot"),
            mode="lines", yaxis="y2",
            hovertemplate="<b>%{x}</b><br>3M Avg: $%{y:,.0f}<extra></extra>",
        ))
        apply_chart_style(fig, height=380)
        fig.update_layout(
            yaxis=dict(title="Order Count", gridcolor="rgba(255,255,255,0.04)"),
            yaxis2=dict(
                title="Revenue (USD)", overlaying="y", side="right",
                color=C_GREEN, gridcolor="rgba(0,0,0,0)",
            ),
            legend=dict(orientation="h", y=1.06),
            barmode="overlay",
        )
        styled_chart(fig, height=380)
        chart_caption(
            "Monthly order volume (bars) and revenue trend (line) with 3-month smoothing.",
            takeaway="Revenue peaks in Q4 indicate strong seasonal demand — pre-build inventory from September."
        )

    st.divider()

    # ── Region + Procurement trend ─────────────────────────────────────
    col5, col6 = st.columns(2)

    with col5:
        section("Revenue by Customer Region")
        region_data = get_orders_by_region(engine)
        if not region_data.empty:
            fig = px.bar(
                region_data.sort_values("total_value_usd"),
                x="total_value_usd", y="customer_region", orientation="h",
                color="total_value_usd",
                color_continuous_scale=[C_BLUE, C_TEAL, C_GREEN],
                labels={"total_value_usd": "Revenue (USD)", "customer_region": "Region"},
                text="total_value_usd",
            )
            fig.update_traces(
                texttemplate="$%{text:,.0f}", textposition="outside",
                textfont=dict(size=10),
            )
            apply_chart_style(fig, height=320)
            fig.update_layout(coloraxis_showscale=False, xaxis=dict(showticklabels=False))
            styled_chart(fig, height=320)
            chart_caption(
                "Delivered order revenue by customer region.",
                takeaway="Focus inventory positioning in highest-revenue regions to minimize outbound lead time."
            )

    with col6:
        section("Cumulative Procurement Spend Trend")
        proc_trend = get_monthly_procurement(engine)
        if not proc_trend.empty:
            proc_trend["cumulative_spend"] = proc_trend["total_cost_usd"].cumsum()
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=proc_trend["year_month"], y=proc_trend["cumulative_spend"],
                mode="lines+markers", fill="tozeroy",
                fillcolor="rgba(15,76,129,0.25)",
                line=dict(color=C_TEAL, width=2.5),
                name="Cumulative Spend",
                hovertemplate="<b>%{x}</b><br>Cumulative: $%{y:,.0f}<extra></extra>",
            ))
            fig.add_trace(go.Bar(
                x=proc_trend["year_month"], y=proc_trend["total_cost_usd"],
                name="Monthly Spend", marker_color="rgba(0,180,216,0.3)",
                yaxis="y2",
                hovertemplate="<b>%{x}</b><br>Monthly: $%{y:,.0f}<extra></extra>",
            ))
            apply_chart_style(fig, height=320)
            fig.update_layout(
                yaxis2=dict(overlaying="y", side="right", gridcolor="rgba(0,0,0,0)"),
                legend=dict(orientation="h", y=1.08),
            )
            styled_chart(fig, height=320)
            chart_caption("Cumulative procurement spend growth vs monthly spend bars.")

    st.divider()

    # ── Data Export ────────────────────────────────────────────────────
    section("📥 Export Raw Data")
    st.html(
        '<div style="font-size:12px;color:#8b949e;margin-bottom:14px;">'
        'Download filtered datasets as CSV for further analysis in Excel, Python, or BI tools.'
        '</div>'
    )
    exp_col1, exp_col2, exp_col3, exp_col4 = st.columns(4)

    with exp_col1:
        if st.button("📦 Inventory Data", use_container_width=True):
            st.download_button(
                "⬇️ Download CSV", data=inventory_df.to_csv(index=False),
                file_name="inventory_data.csv", mime="text/csv", use_container_width=True,
            )
    with exp_col2:
        if st.button("🛒 Orders Data", use_container_width=True):
            st.download_button(
                "⬇️ Download CSV", data=orders_df.to_csv(index=False),
                file_name="orders_data.csv", mime="text/csv", use_container_width=True,
            )
    with exp_col3:
        if st.button("📋 Procurement Data", use_container_width=True):
            st.download_button(
                "⬇️ Download CSV", data=procurement_df.to_csv(index=False),
                file_name="procurement_data.csv", mime="text/csv", use_container_width=True,
            )
    with exp_col4:
        if st.button("🤝 Supplier Data", use_container_width=True):
            sp = get_supplier_performance(engine)
            st.download_button(
                "⬇️ Download CSV", data=sp.to_csv(index=False),
                file_name="supplier_performance.csv", mime="text/csv", use_container_width=True,
            )

    render_recommendations(engine, "analytics")
