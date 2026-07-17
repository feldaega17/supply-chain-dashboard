-- =============================================================
-- analysis.sql
-- Supply Chain Inventory & Procurement Analytics
-- =============================================================
-- All named queries used by the analytics engine.
-- Each query is clearly documented with:
--   - Business question it answers
--   - Key columns returned
--   - Notes on interpretation
-- =============================================================


-- -------------------------------------------------------------
-- Q1: Current Inventory by Product
-- Business: What is the current stock level for each product?
-- Used by: Inventory page → stock table
-- -------------------------------------------------------------
SELECT
    p.product_id,
    p.product_name,
    p.category,
    p.subcategory,
    p.brand,
    p.unit_cost_usd,
    p.unit_price_usd,
    p.gross_margin_pct,
    p.reorder_point,
    SUM(i.stock_quantity)         AS total_stock_units,
    SUM(i.available_quantity)     AS total_available_units,
    SUM(i.reserved_quantity)      AS total_reserved_units,
    SUM(i.inventory_value_usd)    AS total_inventory_value_usd
FROM inventory i
JOIN products p ON i.product_id = p.product_id
WHERE p.is_active = 1
GROUP BY
    p.product_id, p.product_name, p.category, p.subcategory,
    p.brand, p.unit_cost_usd, p.unit_price_usd,
    p.gross_margin_pct, p.reorder_point
ORDER BY total_inventory_value_usd DESC;


-- -------------------------------------------------------------
-- Q2: Total Inventory Value
-- Business: What is our total working capital locked in inventory?
-- Used by: Overview KPI card
-- Note: High value = capital at risk; low value = stockout risk
-- -------------------------------------------------------------
SELECT
    p.category,
    COUNT(DISTINCT p.product_id)  AS product_count,
    SUM(i.stock_quantity)         AS total_units,
    SUM(i.inventory_value_usd)    AS total_value_usd,
    ROUND(
        SUM(i.inventory_value_usd) * 100.0 /
        SUM(SUM(i.inventory_value_usd)) OVER (), 2
    )                             AS value_share_pct
FROM inventory i
JOIN products p ON i.product_id = p.product_id
GROUP BY p.category
ORDER BY total_value_usd DESC;


-- -------------------------------------------------------------
-- Q3: Low Stock Products (requires replenishment)
-- Business: Which products need immediate replenishment?
-- Used by: Inventory page → alerts, Overview → KPI card
-- Threshold: stock_quantity < reorder_point
-- -------------------------------------------------------------
SELECT
    p.product_id,
    p.product_name,
    p.category,
    i.warehouse_id,
    i.stock_quantity,
    i.available_quantity,
    i.reorder_point,
    i.stock_status,
    i.inventory_value_usd,
    -- How many units short of reorder point?
    (i.reorder_point - i.stock_quantity) AS units_below_reorder
FROM inventory i
JOIN products p ON i.product_id = p.product_id
WHERE i.stock_status IN ('Low', 'Critical')
ORDER BY
    CASE i.stock_status WHEN 'Critical' THEN 0 ELSE 1 END ASC,
    i.stock_quantity ASC;


-- -------------------------------------------------------------
-- Q4: Top Products by Revenue
-- Business: Which products drive the most revenue?
-- Used by: Overview page → top products bar chart
-- Note: Based on delivered orders only (excludes cancelled/returned)
-- -------------------------------------------------------------
SELECT
    p.product_name,
    p.category,
    p.subcategory,
    COUNT(o.order_id)         AS order_count,
    SUM(o.quantity)           AS units_sold,
    ROUND(AVG(o.unit_price_usd), 2) AS avg_selling_price,
    SUM(o.total_value_usd)    AS total_revenue_usd
FROM orders o
JOIN products p ON o.product_id = p.product_id
WHERE o.status = 'Delivered'
GROUP BY p.product_name, p.category, p.subcategory
ORDER BY total_revenue_usd DESC
LIMIT 15;


-- -------------------------------------------------------------
-- Q5: Monthly Procurement Spend
-- Business: How is procurement spend trending month over month?
-- Used by: Procurement page → area/line chart
-- Note: Excludes cancelled POs to reflect actual committed spend
-- -------------------------------------------------------------
SELECT
    po_year,
    po_month,
    COUNT(po_id)                  AS po_count,
    SUM(quantity_ordered)         AS total_units_ordered,
    SUM(quantity_received)        AS total_units_received,
    SUM(total_cost_usd)           AS total_cost_usd,
    ROUND(AVG(actual_lead_time_days), 1) AS avg_lead_time_days,
    ROUND(AVG(fill_rate_pct), 1)  AS avg_fill_rate_pct
FROM procurement
WHERE po_status != 'Cancelled'
GROUP BY po_year, po_month
ORDER BY po_year, po_month;


-- -------------------------------------------------------------
-- Q6: Monthly Order Volume
-- Business: How are order volumes trending? Any seasonal patterns?
-- Used by: Procurement page & Overview → trend charts
-- Note: Q4 should show higher volume (holiday season)
-- -------------------------------------------------------------
SELECT
    order_year,
    order_month,
    order_quarter,
    COUNT(order_id)            AS order_count,
    SUM(quantity)              AS total_units_ordered,
    SUM(total_value_usd)       AS total_order_value_usd,
    ROUND(AVG(delivery_days), 1) AS avg_delivery_days,
    SUM(CASE WHEN is_late_delivery = 1 THEN 1 ELSE 0 END) AS late_deliveries
FROM orders
WHERE status != 'Cancelled'
GROUP BY order_year, order_month, order_quarter
ORDER BY order_year, order_month;


-- -------------------------------------------------------------
-- Q7: Supplier Performance Analysis
-- Business: Who are our best/worst performing suppliers?
-- Used by: Suppliers page → performance table & scatter plot
-- Metrics: on-time delivery, defect rate, fill rate, lead time
-- -------------------------------------------------------------
SELECT
    s.supplier_id,
    s.supplier_name,
    s.country,
    s.performance_tier,
    s.defect_rate_pct,
    COUNT(p.po_id)                               AS total_pos,
    SUM(p.total_cost_usd)                        AS total_spend_usd,
    ROUND(AVG(p.actual_lead_time_days), 1)       AS avg_actual_lead_time,
    ROUND(AVG(CAST(p.is_on_time AS REAL)) * 100, 1) AS ontime_delivery_pct,
    ROUND(AVG(p.fill_rate_pct), 1)               AS avg_fill_rate_pct,
    -- Composite score: weighted average of key metrics
    ROUND(
        AVG(CAST(p.is_on_time AS REAL)) * 40
        + (1.0 - s.defect_rate_pct / 100.0) * 30
        + AVG(p.fill_rate_pct) * 0.30
    , 1) AS composite_score
FROM suppliers s
LEFT JOIN procurement p ON s.supplier_id = p.supplier_id
WHERE s.is_active = 1
GROUP BY s.supplier_id, s.supplier_name, s.country,
         s.performance_tier, s.defect_rate_pct
ORDER BY ontime_delivery_pct DESC;


-- -------------------------------------------------------------
-- Q8: Warehouse Utilization
-- Business: Which warehouses are over/under capacity?
-- Used by: Warehouses page → utilization bar + gauge charts
-- Note: Utilization > 85% = High risk; < 50% = Underutilized
-- -------------------------------------------------------------
SELECT
    w.warehouse_id,
    w.warehouse_name,
    w.city,
    w.region,
    w.capacity_units,
    w.used_capacity_units,
    w.current_utilization_pct,
    w.utilization_status,
    w.operating_cost_usd_month,
    COUNT(DISTINCT i.product_id)     AS distinct_products,
    SUM(i.stock_quantity)            AS total_stock_units,
    SUM(i.inventory_value_usd)       AS total_inventory_value_usd,
    -- Cost efficiency: operating cost per unit stored
    ROUND(
        w.operating_cost_usd_month * 1.0 /
        NULLIF(SUM(i.stock_quantity), 0), 4
    ) AS cost_per_unit_stored
FROM warehouses w
LEFT JOIN inventory i ON w.warehouse_id = i.warehouse_id
WHERE w.is_active = 1
GROUP BY w.warehouse_id, w.warehouse_name, w.city, w.region,
         w.capacity_units, w.used_capacity_units,
         w.current_utilization_pct, w.utilization_status,
         w.operating_cost_usd_month
ORDER BY w.current_utilization_pct DESC;


-- -------------------------------------------------------------
-- Q9: Inventory Trend (Monthly Average Stock)
-- Business: Is our inventory level growing, shrinking, or stable?
-- Used by: Analytics page → trend line chart
-- Note: Based on last_restock_date as a proxy for time dimension
-- -------------------------------------------------------------
SELECT
    strftime('%Y-%m', last_restock_date)  AS restock_month,
    COUNT(inventory_id)                    AS restock_events,
    ROUND(AVG(stock_quantity), 0)          AS avg_stock_quantity,
    SUM(stock_quantity)                    AS total_stock_units,
    ROUND(AVG(inventory_value_usd), 2)    AS avg_inventory_value_usd
FROM inventory
WHERE last_restock_date IS NOT NULL
GROUP BY restock_month
ORDER BY restock_month;


-- -------------------------------------------------------------
-- Q10: Lead Time Analysis by Supplier Country
-- Business: Which source countries have the longest lead times?
-- Used by: Suppliers page → lead time distribution histogram
-- Note: Drives dual-sourcing and safety stock decisions
-- -------------------------------------------------------------
SELECT
    s.country,
    COUNT(p.po_id)                               AS total_shipments,
    ROUND(AVG(p.actual_lead_time_days), 1)       AS avg_lead_time_days,
    MIN(p.actual_lead_time_days)                 AS min_lead_time,
    MAX(p.actual_lead_time_days)                 AS max_lead_time,
    -- Lead time variance: high variance = unreliable supplier
    ROUND(
        (MAX(p.actual_lead_time_days) - MIN(p.actual_lead_time_days))
        / NULLIF(AVG(p.actual_lead_time_days), 0) * 100, 1
    ) AS lead_time_variance_pct
FROM procurement p
JOIN suppliers s ON p.supplier_id = s.supplier_id
WHERE p.actual_lead_time_days > 0
GROUP BY s.country
ORDER BY avg_lead_time_days DESC;


-- -------------------------------------------------------------
-- Q11: Top Categories by Inventory Value
-- Business: Which product categories represent the largest inventory investment?
-- Used by: Overview page → treemap, pie chart
-- -------------------------------------------------------------
SELECT
    p.category,
    p.subcategory,
    COUNT(DISTINCT p.product_id)      AS product_count,
    SUM(i.stock_quantity)             AS total_stock_units,
    SUM(i.inventory_value_usd)        AS total_value_usd,
    ROUND(AVG(p.gross_margin_pct), 2) AS avg_margin_pct,
    -- Identify any subcategories with low stock issues
    SUM(CASE WHEN i.stock_status IN ('Low','Critical') THEN 1 ELSE 0 END) AS low_stock_sku_count
FROM inventory i
JOIN products p ON i.product_id = p.product_id
WHERE p.is_active = 1
GROUP BY p.category, p.subcategory
ORDER BY total_value_usd DESC;
