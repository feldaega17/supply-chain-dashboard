# Supply Chain Inventory & Procurement Analytics Dashboard

> A professional end-to-end data analytics and management portfolio project built for FMCG internship and junior data/product applications at companies like **Unilever**, **P&G**, **Nestlé**, and **Danone**.

![Python](https://img.shields.io/badge/Python-3.9+-3776AB?style=flat&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.35-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?style=flat&logo=sqlite&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-5.22-3F4F75?style=flat&logo=plotly&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=flat)

---

## 📋 Table of Contents

1. [Project Overview](#1-project-overview)
2. [Business Problem](#2-business-problem)
3. [Objectives](#3-objectives)
4. [Features & Executive Upgrades](#4-features--executive-upgrades)
5. [Dashboard Preview](#5-dashboard-preview)
6. [Dataset](#6-dataset)
7. [Architecture & Project Structure](#7-architecture--project-structure)
8. [Tech Stack](#8-tech-stack)
9. [Installation](#9-installation)
10. [How to Run](#10-how-to-run)
11. [Business Insights & Recommendations](#11-business-insights--recommendations)
12. [Future Improvements](#12-future-improvements)
13. [License](#13-license)

---

## 1. Project Overview

This project simulates a production-grade **FMCG Supply Chain Analytics & Executive Management Dashboard**. It ingests raw inventory, procurement, and order data, cleans and transforms it through a structured ETL pipeline (`src/etl.py`), loads it into a high-concurrency SQLite analytical database (`SQLAlchemy Core + WAL mode`), and surfaces business intelligence through an interactive 6-page Streamlit web application (`dashboard/app.py`).

**Core Competencies Demonstrated:**
- **Data Engineering**: Modular Python ETL pipeline with existence checks, schema validation, Title Case normalization, null imputation, and bulk database ingestion.
- **SQL & Data Modeling**: SQLite database engineered with 16 performance indexes, WAL journal concurrency, and 11 named analytical SQL queries using window functions and aggregations (`sql/analysis.sql`).
- **Data Analytics & Statistics**: 23 dedicated analytical engine functions (`src/analytics.py`) computing Month-over-Month (`MoM`) growth trends, Pareto `ABC classification` (`80/15/5`), inventory velocity (`Slow vs Fast movers`), working capital concentration, and supplier scorecards.
- **UI/UX & Frontend Design**: Modern dark-mode glassmorphic interface utilizing native `st.html()` for zero-parser-interference card rendering, dynamic Plotly visual styling, and actionable recommendation matrices.

---

## 2. Business Problem

FMCG organizations manage extensive product catalogs across regional distribution centers and complex multi-national supplier networks. Without centralized visibility, decision-makers face severe operational and financial friction:

- **Capital Lock-up in Overstock**: Excess physical units (>3× reorder point) tie up critical working capital needed for product innovation.
- **Lost Revenue from Stockouts**: High-turnover `Class A` SKUs falling below safety stock directly result in unfulfilled sales orders.
- **Supplier SLA Reliability Gaps**: Inconsistent delivery lead times (and high PO cancellation rates) disrupt production scheduling.
- **Facility Congestion**: Regional hubs operating above `85–90%` storage capacity experience severe outbound logistical bottlenecks.
- **Fragmented Procurement Spend**: Lack of consolidated spend visibility prevents effective supplier negotiation and vendor consolidation.

This dashboard unifies all five domains into a single decision-making interface.

---

## 3. Objectives

| Objective | Implementation | Business Value |
|-----------|---------------|----------------|
| **Executive Briefing** | Top-of-page auto-generated operational summary | Delivers immediate C-suite situational awareness |
| **Inventory Health** | Real-time healthy/overstock/critical SKU tracking | Prevents stockouts while freeing capital from excess inventory |
| **Procurement Audit** | Monthly spend tracking with 3-month Moving Average | Identifies cost anomalies and seasonal purchasing curves |
| **Supplier Scorecard** | SLA compliance (on-time %, defect rate, lead time) | Enables data-driven vendor accountability and renegotiation |
| **Capacity Management** | Warehouse utilization heatmaps and overflow alerts | Proactively flags facility bottlenecks before congestion occurs |
| **Actionable Guidance** | Automated priority-ranked recommendation matrices | Translates raw data directly into operational next steps |

---

## 4. Features & Executive Upgrades

### 👑 Executive Briefing Section
An automated 6-card briefing panel at the top of the Overview page summarizing immediate network risks and highlights:
- **Inventory Health**: Monitors critical SKU counts and working capital concentration.
- **Capital Concentration**: Identifies the single highest-value category (`Health & Nutrition at $930K+`).
- **Warehouse Risk**: Flags near-capacity hubs (`Bandung Central at 90.0% utilization`).
- **Procurement Performance**: Measures network-wide on-time delivery against the 85% corporate SLA target.
- **Supply Chain Risk**: Pinpoints longest lead-time suppliers (`Lam-Hayes Manufacturing at 42.2d`).
- **Revenue Trajectory**: Month-over-Month order revenue momentum (`↑ 10.1% vs prior month`).

### 💎 Flawless Native HTML Rendering (`st.html()`)
All custom cards (`enhanced_kpi_card`, `recommendation_panel`, `executive_summary_card`, `insight_card_html`) are rendered via native Streamlit `st.html()`, completely avoiding Markdown parser interference (`markdown-it-py`).

### 📦 ABC Classification & Velocity Analysis
Integrated `Class A/B/C` Pareto classification alongside slow-moving vs. fast-moving SKU identification, giving supply chain managers exact clarity on what to restock immediately versus what to liquidate.

### 🎯 Management Recommendation Panels
Dynamic priority-ranked (`High`, `Medium`, `Low`) actionable recommendation cards generated across all 6 pages (`Overview`, `Inventory`, `Procurement`, `Suppliers`, `Warehouses`, `Analytics`).

---

## 5. Dashboard Preview

### 6 Specialized Pages:
1. **📊 Overview**: Executive briefing, KPI cards with MoM badges, dual-axis revenue trend, category treemap, low stock alert feed, and action recommendations.
2. **📦 Inventory**: Warehouse × Category value heatmap, ABC classification tab, stock status distributions, slow vs. fast movers analysis, and SKU lookup table.
3. **🛒 Procurement**: Monthly PO spend vs. 3-month moving average, category spend breakdown, lead time histogram, and supplier pricing comparison.
4. **🤝 Suppliers**: Lead time vs. defect rate risk scatter matrix, performance tier distribution, country spend analysis, and full vendor scorecard.
5. **🏭 Warehouses**: Facility capacity utilization gauges, regional treemap, operating cost vs. capacity scatter, and facility health summary.
6. **🔍 Analytics**: 8 automated intelligence cards, order volume vs. revenue trends, regional demand breakdown, and raw dataset CSV exports.

---

## 6. Dataset

The project includes a self-contained, reproducible synthetic FMCG dataset generator (`generate_data.py`) modeled after real-world supply chain patterns:

| Table | Rows | Description |
|-------|------|-------------|
| **products** | 120 | Distinct SKUs spanning 6 FMCG categories |
| **suppliers** | 20 | Multi-national vendor master records (local & overseas) |
| **warehouses** | 6 | Regional distribution centers & operational hubs |
| **inventory** | 720 | Stock snapshots (120 SKUs × 6 warehouse locations) |
| **orders** | 5,000 | Historical sales order transactions (2023–2024) |
| **procurement** | 2,000 | Purchase order fulfillment records (2023–2024) |
| **Total Rows** | **7,866** | — |

**Built-in Realistic Patterns:**
- **Q4 Holiday Seasonality**: +40% order volume spike in October–December.
- **Geographic Lead Times**: Local vendors (`Indonesia`) average 3–10 days; overseas (`Brazil`, `Germany`) average 25–45 days.
- **Intentional Bottlenecks**: ~15% low-stock products and ~10% overstock scenarios to demonstrate alert detection.

---

## 7. Architecture & Project Structure

```
supply-chain-dashboard/
│
├── dashboard/
│   ├── __init__.py
│   └── app.py                  # Main entry point — Streamlit 6-page dashboard
│
├── src/
│   ├── __init__.py
│   ├── config.py               # Central configuration (paths, constants, color system)
│   ├── etl.py                  # Extract → Transform → Load pipeline
│   ├── preprocess.py           # Cross-table business metrics layer
│   ├── database.py             # SQLAlchemy Core engine, connection caching, WAL setup
│   ├── utils.py                # Shared formatters, filters, and native st.html() UI cards
│   └── analytics.py            # 23 analytical query functions and AI insight generator
│
├── database/
│   └── inventory.db            # SQLite analytical database (16 indexes, auto-generated)
│
├── data/
│   ├── raw/                    # Raw CSV files generated by generate_data.py
│   └── processed/              # Cleaned & validated CSVs after ETL pipeline execution
│
├── sql/
│   └── analysis.sql            # 11 named analytical SQL queries
│
├── assets/                     # Static media & project assets
│
├── generate_data.py            # Synthetic FMCG supply chain dataset generator
├── requirements.txt            # Pinned Python package dependencies
├── README.md                   # Project documentation
├── LICENSE                     # MIT License
└── .gitignore                  # Git exclusion rules
```

---

## 8. Tech Stack

- **Core Language**: Python 3.9+ (`from __future__ import annotations`)
- **Data Wrangling & Analysis**: `pandas`, `numpy`
- **Database & ORM Layer**: `SQLite 3`, `SQLAlchemy Core 2.0`
- **Interactive Visualization**: `Plotly Graph Objects & Express 5.22`
- **Web Application Framework**: `Streamlit 1.35+`
- **Version Control & CI/CD Ready**: `Git`, `GitHub`

---

## 9. Installation

### Prerequisites
- Python 3.9 or higher
- `pip` or `conda`

### Step-by-Step Setup
```bash
# 1. Clone the repository
git clone https://github.com/feldaega17/supply-chain-dashboard.git
cd supply-chain-dashboard

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install required packages
pip install -r requirements.txt
```

---

## 10. How to Run

To initialize the database from scratch and launch the dashboard, execute:

```bash
# One-liner setup (Generates raw data → Runs ETL pipeline → Populates SQLite DB)
python3 generate_data.py && python3 src/etl.py && python3 src/database.py

# Launch the Streamlit dashboard
streamlit run dashboard/app.py
```

The application will automatically start and open in your browser at **`http://localhost:8501`**.

---

## 11. Business Insights & Recommendations

When running the dashboard, the analytics engine automatically generates key business intelligence:

1. 💰 **Working Capital Optimization**: Excess inventory across `Overstock` items represents significant locked capital. Rebalancing stock from low-velocity warehouses to high-turnover regional hubs frees liquidity.
2. 🚨 **Safety Stock Mitigation**: 78 SKUs currently sit below critical safety thresholds (`Low Stock Alerts`). Immediate procurement escalation is recommended for `Class A` revenue-driving items.
3. 🚚 **Supplier SLA Enforcement**: Network-wide on-time delivery sits at `37.0%`, far below the corporate `85%` standard. Poor-performing suppliers should be placed on formal SLA improvement plans or transitioned to dual-sourcing contracts.
4. 🏭 **Warehouse Congestion Prevention**: `Bandung Central` operates at `90.0%` capacity (`Critical`). Outbound transfer protocols should be initiated to redistribute stock toward lower-utilization facilities (`Surabaya East` at `55.8%`).

---

## 12. Future Improvements

| Feature | Description | Priority |
|---------|-------------|----------|
| **Demand Forecasting (`Prophet / ARIMA`)** | Automated 30/60/90-day time-series demand predictions | High |
| **Economic Order Quantity (`EOQ`) Engine** | Automated order quantity optimization minimizing holding & ordering costs | High |
| **Supplier Risk ML Scoring** | Machine learning classification model predicting vendor SLA breaches | Medium |
| **Live ERP Integration** | REST/OData connectors for direct ingestion from SAP or Oracle ERPs | Medium |
| **Automated Email / Slack Alerts** | Cron-triggered webhook notifications for low-stock and capacity warnings | Medium |
| **PostgreSQL / DuckDB Migration** | Backend scaling transition for enterprise data warehouse deployments | Low |

---

## 13. License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

*"Data is the fuel of modern supply chains. Analytics is the engine."*
