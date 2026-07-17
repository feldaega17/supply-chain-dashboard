"""
utils.py
========
Shared utilities for the Streamlit dashboard.

Contains:
  - Data loaders with Streamlit caching
  - Number/currency formatters
  - Filter application helpers
  - Chart styling helpers
  - Badge renderers for metric cards
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from typing import Optional
import pandas as pd
import streamlit as st
from sqlalchemy import Engine

from src.config import (
    CHART_COLORS,
    COLOR_ACCENT,
    COLOR_DANGER,
    COLOR_SUCCESS,
    COLOR_WARNING,
    PLOTLY_TEMPLATE,
    DATABASE_URL,
)
from src.database import get_engine


# ---------------------------------------------------------------------------
# Engine singleton (cached at session level)
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner=False)
def get_cached_engine() -> Engine:
    """
    Return a cached SQLAlchemy Engine.

    Streamlit's cache_resource keeps this alive for the session lifetime
    — avoids reconnecting on every rerun.
    """
    return get_engine()


# ---------------------------------------------------------------------------
# Data loaders (cached per query)
# ---------------------------------------------------------------------------

@st.cache_data(ttl=300, show_spinner=False)
def load_table(_engine: Engine, table: str) -> pd.DataFrame:
    """
    Load a full table from SQLite into a DataFrame.

    The underscore prefix on _engine prevents Streamlit from hashing
    the Engine object (which is not hashable).

    Args:
        _engine: SQLAlchemy Engine (not hashed by Streamlit).
        table: Table name to load.

    Returns:
        Full table as a DataFrame.
    """
    from src.database import run_query
    return run_query(f"SELECT * FROM {table}", _engine)


@st.cache_data(ttl=300, show_spinner=False)
def load_kpis(_engine: Engine) -> dict:
    """Load all KPI summary metrics (cached 5 minutes)."""
    from src.analytics import get_kpi_summary
    return get_kpi_summary(_engine)


# ---------------------------------------------------------------------------
# Number formatters
# ---------------------------------------------------------------------------

def fmt_currency(value: float, prefix: str = "$") -> str:
    """
    Format a float as a human-readable currency string.

    Examples:
        1_234_567.89  → "$1.23M"
        45_678.0      → "$45.68K"
        999.5         → "$999.50"
    """
    if value >= 1_000_000:
        return f"{prefix}{value / 1_000_000:.2f}M"
    elif value >= 1_000:
        return f"{prefix}{value / 1_000:.2f}K"
    else:
        return f"{prefix}{value:,.2f}"


def fmt_number(value: float | int, decimals: int = 0) -> str:
    """
    Format a number with thousand separators and optional decimals.

    Examples:
        1_234_567 → "1,234,567"
        3.14159   → "3.14"  (with decimals=2)
    """
    if decimals == 0:
        return f"{int(value):,}"
    return f"{value:,.{decimals}f}"


def fmt_pct(value: float, decimals: int = 1) -> str:
    """Format a float as a percentage string."""
    return f"{value:.{decimals}f}%"


def delta_badge(current: float, previous: float, higher_is_better: bool = True) -> str:
    """
    Generate a colored delta string for metric cards.

    Args:
        current: Current period value.
        previous: Previous period value (comparison baseline).
        higher_is_better: If True, positive delta = green; else reverse.

    Returns:
        Formatted string like "+12.3%" or "-5.1%"
    """
    if previous == 0:
        return "N/A"
    delta = (current - previous) / abs(previous) * 100
    if higher_is_better:
        return f"+{delta:.1f}%" if delta >= 0 else f"{delta:.1f}%"
    else:
        return f"{delta:.1f}%" if delta >= 0 else f"+{abs(delta):.1f}%"


# ---------------------------------------------------------------------------
# Filter helpers
# ---------------------------------------------------------------------------

def apply_date_filter(
    df: pd.DataFrame,
    date_col: str,
    start_date: Optional[pd.Timestamp],
    end_date: Optional[pd.Timestamp],
) -> pd.DataFrame:
    """
    Filter a DataFrame by a date column range.

    Args:
        df: Input DataFrame.
        date_col: Name of the datetime column to filter on.
        start_date: Inclusive start date (None = no lower bound).
        end_date: Inclusive end date (None = no upper bound).

    Returns:
        Filtered DataFrame.
    """
    if date_col not in df.columns:
        return df

    # Ensure column is datetime
    if not pd.api.types.is_datetime64_any_dtype(df[date_col]):
        df = df.copy()
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

    mask = pd.Series([True] * len(df), index=df.index)
    if start_date:
        mask &= df[date_col] >= pd.Timestamp(start_date)
    if end_date:
        mask &= df[date_col] <= pd.Timestamp(end_date)

    return df[mask]


def apply_multiselect_filter(
    df: pd.DataFrame,
    col: str,
    selected: list[str],
) -> pd.DataFrame:
    """
    Filter DataFrame rows where col value is in selected list.

    If selected is empty, returns df unchanged (no filter applied).

    Args:
        df: Input DataFrame.
        col: Column name to filter on.
        selected: List of allowed values.

    Returns:
        Filtered DataFrame.
    """
    if not selected or col not in df.columns:
        return df
    return df[df[col].isin(selected)]


def get_filter_options(df: pd.DataFrame, col: str) -> list[str]:
    """
    Get sorted unique values from a column for use in multiselect widgets.

    Args:
        df: Source DataFrame.
        col: Column name.

    Returns:
        Sorted list of unique non-null string values.
    """
    if col not in df.columns:
        return []
    return sorted(df[col].dropna().unique().tolist())


# ---------------------------------------------------------------------------
# Chart style helpers
# ---------------------------------------------------------------------------

def get_chart_colors(n: int) -> list[str]:
    """
    Return n chart colors cycling through the palette.

    Args:
        n: Number of colors needed.

    Returns:
        List of hex color strings.
    """
    return [CHART_COLORS[i % len(CHART_COLORS)] for i in range(n)]


def apply_chart_style(fig, title: str = "", height: int = 400) -> None:
    """
    Apply consistent dark theme styling to a Plotly figure in-place.

    Args:
        fig: Plotly Figure object.
        title: Optional chart title.
        height: Chart height in pixels.
    """
    fig.update_layout(
        template=PLOTLY_TEMPLATE,
        height=height,
        title=dict(
            text=title,
            font=dict(size=15, color="#e6edf3"),
            x=0.01,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#8b949e", size=12),
        margin=dict(l=10, r=10, t=50 if title else 20, b=10),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            bordercolor="rgba(255,255,255,0.1)",
            borderwidth=1,
        ),
    )
    fig.update_xaxes(
        gridcolor="rgba(255,255,255,0.05)",
        zerolinecolor="rgba(255,255,255,0.1)",
    )
    fig.update_yaxes(
        gridcolor="rgba(255,255,255,0.05)",
        zerolinecolor="rgba(255,255,255,0.1)",
    )


# ---------------------------------------------------------------------------
# Status badge HTML
# ---------------------------------------------------------------------------

STATUS_COLORS: dict[str, str] = {
    "Critical": COLOR_DANGER,
    "Low": "#ff9f43",
    "Normal": COLOR_SUCCESS,
    "Overstock": COLOR_ACCENT,
    "Excellent": COLOR_SUCCESS,
    "Good": COLOR_ACCENT,
    "Fair": COLOR_WARNING,
    "Poor": COLOR_DANGER,
    "High": COLOR_DANGER,
    "Moderate": COLOR_WARNING,
    "Delivered": COLOR_SUCCESS,
    "In Transit": COLOR_ACCENT,
    "Processing": COLOR_WARNING,
    "Cancelled": COLOR_DANGER,
    "Returned": "#ff9f43",
}


def status_badge(status: str) -> str:
    """
    Render a colored inline HTML badge for a status value.

    Args:
        status: Status string (e.g., 'Critical', 'Delivered').

    Returns:
        HTML string with styled badge.
    """
    color = STATUS_COLORS.get(status, "#8b949e")
    return (
        f'<span style="background:{color}22;color:{color};'
        f'padding:2px 8px;border-radius:4px;font-size:12px;'
        f'font-weight:600;border:1px solid {color}44;">{status}</span>'
    )


def insight_card_html(insight: dict[str, str]) -> str:
    """
    Render an insight as a styled HTML card.

    Args:
        insight: Dictionary with keys: type, icon, title, detail.

    Returns:
        HTML string for the insight card.
    """
    type_colors = {
        "success": COLOR_SUCCESS,
        "warning": COLOR_WARNING,
        "danger": COLOR_DANGER,
        "info": COLOR_ACCENT,
    }
    color = type_colors.get(insight.get("type", "info"), COLOR_ACCENT)
    return (
        f'<div style="background:rgba(255,255,255,0.03);border-left:4px solid {color};'
        f'border-radius:8px;padding:14px 18px;margin-bottom:12px;">'
        f'<div style="font-size:16px;font-weight:700;color:#e6edf3;margin-bottom:4px;">'
        f'{insight["icon"]} {insight["title"]}</div>'
        f'<div style="font-size:13px;color:#8b949e;line-height:1.5;">{insight["detail"]}</div>'
        f'</div>'
    )




# ---------------------------------------------------------------------------
# Enhanced KPI card with trend, delta, status, and context
# ---------------------------------------------------------------------------

PRIORITY_COLORS: dict[str, str] = {
    "HIGH": COLOR_DANGER,
    "MEDIUM": COLOR_WARNING,
    "LOW": COLOR_ACCENT,
}

PRIORITY_BG: dict[str, str] = {
    "HIGH": "rgba(239,71,111,0.08)",
    "MEDIUM": "rgba(255,209,102,0.08)",
    "LOW": "rgba(0,180,216,0.08)",
}


def trend_badge_html(delta_pct: float, higher_is_better: bool = True) -> str:
    """
    Render a compact trend badge: ▲ +8.4% (green) or ▼ -5.2% (red).

    Args:
        delta_pct: Percentage change (positive = up, negative = down).
        higher_is_better: Green = up when True; Green = down when False.
    """
    if abs(delta_pct) < 0.1:
        return '<span style="color:#8b949e;font-size:11px;font-weight:600;">→ Flat</span>'

    going_up = delta_pct > 0
    is_good = going_up if higher_is_better else not going_up
    color = COLOR_SUCCESS if is_good else COLOR_DANGER
    arrow = "▲" if going_up else "▼"
    sign = "+" if going_up else ""
    return (
        f'<span style="color:{color};font-size:11px;font-weight:700;">'
        f'{arrow} {sign}{delta_pct:.1f}% vs last month'
        f'</span>'
    )


def kpi_status_label(value: float, thresholds: tuple, labels: tuple, colors: tuple) -> str:
    """
    Render a status label (e.g., 'Healthy', 'Warning', 'Critical').

    Args:
        value: Current metric value.
        thresholds: Tuple of (low, high) boundaries.
        labels: Tuple of (low_label, mid_label, high_label).
        colors: Tuple of (low_color, mid_color, high_color).
    """
    if value <= thresholds[0]:
        label, color = labels[0], colors[0]
    elif value <= thresholds[1]:
        label, color = labels[1], colors[1]
    else:
        label, color = labels[2], colors[2]

    return (
        f'<span style="background:{color}22;color:{color};'
        f'padding:2px 8px;border-radius:12px;font-size:10px;'
        f'font-weight:700;letter-spacing:0.5px;text-transform:uppercase;'
        f'border:1px solid {color}44;">{label}</span>'
    )


def enhanced_kpi_card(
    icon: str,
    label: str,
    value: str,
    context: str,
    delta_pct: float = 0.0,
    higher_is_better: bool = True,
    status_label: str = "",
    status_color: str = "",
) -> str:
    """
    Render a full professional KPI card with value, trend, delta, status, and context.

    Args:
        icon: Emoji icon.
        label: KPI name (e.g., "Inventory Value").
        value: Formatted value string (e.g., "$2.12M").
        context: One-sentence business description.
        delta_pct: Month-over-month % change (0 = no trend shown).
        higher_is_better: Determines color direction of delta.
        status_label: Optional status text (e.g., "Critical", "Healthy").
        status_color: Hex color for the status badge.
    """
    trend_html = trend_badge_html(delta_pct, higher_is_better) if abs(delta_pct) >= 0.1 else ""
    status_html = ""
    if status_label and status_color:
        status_html = (
            f'<span style="background:{status_color}22;color:{status_color};'
            f'padding:1px 7px;border-radius:10px;font-size:10px;font-weight:700;'
            f'letter-spacing:0.5px;text-transform:uppercase;border:1px solid {status_color}33;">'
            f'{status_label}</span>'
        )

    html = (
        f'<div style="background:linear-gradient(135deg,#161b22 0%,#1c2128 100%);'
        f'border:1px solid rgba(255,255,255,0.07);border-radius:14px;'
        f'padding:18px 20px;height:100%;transition:all 0.2s ease;'
        f'position:relative;overflow:hidden;">'
        f'<div style="position:absolute;top:0;right:0;width:60px;height:60px;'
        f'background:rgba(0,180,216,0.05);border-radius:0 14px 0 60px;"></div>'
        f'<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">'
        f'<div style="font-size:20px;">{icon}</div>{status_html}</div>'
        f'<div style="font-size:26px;font-weight:700;color:#e6edf3;line-height:1.1;margin-bottom:4px;">{value}</div>'
        f'<div style="font-size:11px;font-weight:600;color:#8b949e;text-transform:uppercase;'
        f'letter-spacing:0.7px;margin-bottom:6px;">{label}</div>'
        + (f'<div style="margin-bottom:6px;">{trend_html}</div>' if trend_html else '')
        + f'<div style="font-size:11px;color:#484f58;line-height:1.4;'
        f'border-top:1px solid rgba(255,255,255,0.05);padding-top:6px;margin-top:4px;">{context}</div>'
        f'</div>'
    )
    return html


def recommendation_panel(recommendations: list[dict[str, str]], title: str = "Management Recommendations") -> str:
    """
    Render a styled management recommendations panel.

    Args:
        recommendations: List of {priority, icon, action, rationale} dicts.
        title: Panel section title.
    """
    if not recommendations:
        return ""

    items_html = ""
    for rec in recommendations:
        priority = rec.get("priority", "LOW")
        color = PRIORITY_COLORS.get(priority, COLOR_ACCENT)
        bg = PRIORITY_BG.get(priority, "rgba(0,180,216,0.05)")
        items_html += (
            f'<div style="display:flex;align-items:flex-start;gap:14px;padding:12px 16px;'
            f'background:{bg};border:1px solid {color}22;border-left:3px solid {color};'
            f'border-radius:8px;margin-bottom:8px;">'
            f'<div style="font-size:18px;flex-shrink:0;margin-top:1px;">{rec.get("icon","💡")}</div>'
            f'<div style="flex:1;">'
            f'<div style="margin-bottom:3px;">'
            f'<span style="background:{color}22;color:{color};padding:1px 7px;'
            f'border-radius:10px;font-size:10px;font-weight:700;'
            f'letter-spacing:0.5px;text-transform:uppercase;">{priority}</span></div>'
            f'<div style="font-size:13px;font-weight:600;color:#e6edf3;margin-bottom:3px;line-height:1.4;">'
            f'{rec.get("action", "")}</div>'
            f'<div style="font-size:11px;color:#8b949e;line-height:1.5;">'
            f'{rec.get("rationale", "")}</div>'
            f'</div></div>'
        )

    return (
        f'<div style="margin-top:8px;">'
        f'<div style="display:flex;align-items:center;gap:10px;font-size:14px;font-weight:700;'
        f'color:#e6edf3;margin-bottom:12px;padding-bottom:10px;'
        f'border-bottom:1px solid rgba(255,255,255,0.06);">'
        f'<span style="font-size:18px;">🎯</span> {title}</div>'
        f'{items_html}</div>'
    )


def executive_summary_card(item: dict[str, str]) -> str:
    """
    Render one executive summary bullet as an HTML card.

    Args:
        item: {category, icon, headline, detail, status}
    """
    type_colors = {
        "success": COLOR_SUCCESS,
        "warning": COLOR_WARNING,
        "danger": COLOR_DANGER,
        "info": COLOR_ACCENT,
    }
    color = type_colors.get(item.get("status", "info"), COLOR_ACCENT)
    return (
        f'<div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.06);'
        f'border-left:3px solid {color};border-radius:10px;padding:14px 18px;margin-bottom:10px;">'
        f'<div style="display:flex;align-items:flex-start;gap:12px;">'
        f'<div style="font-size:22px;flex-shrink:0;">{item.get("icon","📊")}</div>'
        f'<div>'
        f'<div style="font-size:10px;font-weight:700;color:{color};text-transform:uppercase;'
        f'letter-spacing:0.8px;margin-bottom:3px;">{item.get("category","")}</div>'
        f'<div style="font-size:14px;font-weight:600;color:#e6edf3;margin-bottom:4px;line-height:1.3;">'
        f'{item.get("headline","")}</div>'
        f'<div style="font-size:12px;color:#8b949e;line-height:1.5;">{item.get("detail","")}</div>'
        f'</div></div></div>'
    )


def chart_caption(description: str, takeaway: str = "") -> None:
    """
    Render a business description + key takeaway below a chart.

    Args:
        description: One sentence explaining what the chart shows.
        takeaway: Optional key insight highlighted in accent color.
    """
    html = f'<div style="font-size:12px;color:#8b949e;margin-top:4px;padding:0 4px;">{description}'
    if takeaway:
        html += (
            f' <span style="color:#00b4d8;font-weight:600;">Key takeaway: {takeaway}</span>'
        )
    html += "</div>"
    st.html(html)

