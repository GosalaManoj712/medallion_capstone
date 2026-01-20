import pandas as pd
from sqlalchemy import create_engine, text
from datetime import datetime

# ------------------------
# CONFIG
# ------------------------
DB_URL = "postgresql+psycopg2://postgres:root@localhost:5432/medallion_capstone"
engine = create_engine(DB_URL)

# ------------------------
# SCHEMA CREATION
# ------------------------
with engine.begin() as conn:
    conn.execute(text("CREATE SCHEMA IF NOT EXISTS gold;"))

print("🏗️ Building Gold Layer...")

# ------------------------
# 1️⃣ DASHBOARD SALES TABLE (Main Table)
# ------------------------
gold_query = """
DROP TABLE IF EXISTS gold.dashboard_sales;
CREATE TABLE gold.dashboard_sales AS
SELECT
    o.order_id,
    o.customer_id,
    o.order_date,
    o.order_status,
    c.customer_name,
    c.email,
    c.country,
    c.signup_date,
    pr.product_name,
    pr.category,
    pr.price,
    pr.cost_price,
    pr.current_stock,
    pr.reorder_level,
    p.payment_id,
    p.payment_method,
    p.payment_status,
    p.payment_date,
    COALESCE(p.amount, 0) AS amount,
    EXTRACT(YEAR FROM TO_DATE(o.order_date, 'MM/DD/YYYY')) AS year,
    EXTRACT(MONTH FROM TO_DATE(o.order_date, 'MM/DD/YYYY')) AS month
FROM silver.orders o
LEFT JOIN silver.customers c 
    ON o.customer_id = c.customer_id
LEFT JOIN silver.order_items oi 
    ON o.order_id = oi.order_id
LEFT JOIN silver.products pr 
    ON oi.product_id = pr.product_id
INNER JOIN silver.payments p 
    ON o.order_id = p.order_id
WHERE p.payment_status = 'Paid';
"""

with engine.begin() as conn:
    conn.execute(text(gold_query))
print("✅ Gold table 'dashboard_sales' created successfully!")

# ------------------------
# 2️⃣ AGGREGATE TABLE 1: Monthly Revenue Summary
# ------------------------
monthly_agg = """
DROP TABLE IF EXISTS gold.monthly_revenue;
CREATE TABLE gold.monthly_revenue AS
SELECT
    year,
    month,
    SUM(amount) AS total_revenue,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(DISTINCT customer_id) AS total_customers,
    ROUND(CAST(SUM(amount) / NULLIF(COUNT(DISTINCT order_id), 0) AS NUMERIC), 2)
FROM gold.dashboard_sales
GROUP BY year, month
ORDER BY year, month;
"""

with engine.begin() as conn:
    conn.execute(text(monthly_agg))
print("📅 Gold table 'monthly_revenue' created successfully!")

# ------------------------
# 3️⃣ AGGREGATE TABLE 2: Product Performance
# ------------------------
product_agg = """
DROP TABLE IF EXISTS gold.product_performance;
CREATE TABLE gold.product_performance AS
SELECT
    category,
    product_name,
    SUM(amount) AS total_sales,
    COUNT(DISTINCT order_id) AS total_orders,
    SUM(price - cost_price) AS total_margin,
    ROUND(CAST(AVG(price) AS NUMERIC), 2) AS avg_price,
ROUND(CAST(AVG(cost_price) AS NUMERIC), 2) AS avg_cost,
SUM(current_stock) AS total_stock
FROM gold.dashboard_sales
GROUP BY category, product_name
ORDER BY total_sales DESC;
"""

with engine.begin() as conn:
    conn.execute(text(product_agg))
print("📦 Gold table 'product_performance' created successfully!")

# ------------------------
# 4️⃣ RECONCILIATION CHECK
# ------------------------
revenue_check_query = """
SELECT 
    (SELECT SUM(amount) FROM silver.payments WHERE payment_status = 'Paid') AS silver_revenue,
    (SELECT SUM(amount) FROM gold.dashboard_sales) AS gold_revenue;
"""

with engine.begin() as conn:
    df_check = pd.read_sql(revenue_check_query, conn)

silver_revenue = df_check.loc[0, "silver_revenue"]
gold_revenue = df_check.loc[0, "gold_revenue"]
diff = round((silver_revenue or 0) - (gold_revenue or 0), 2)

print(f"💰 Silver Revenue: {silver_revenue:,.2f}")
print(f"💰 Gold Revenue: {gold_revenue:,.2f}")
print(f"🔍 Difference: {diff:,.2f}")

if abs(diff) < 1:
    print("✅ Reconciliation passed — Gold and Silver match closely!")
else:
    print("⚠️ Reconciliation mismatch detected! Check join logic or payment filters.")

# ------------------------
# 5️⃣ NULL VALIDATION CHECK
# ------------------------
null_check_query = """
SELECT 
    COUNT(*) AS total_rows,
    COUNT(amount) AS non_null_amounts,
    COUNT(*) - COUNT(amount) AS null_amounts
FROM gold.dashboard_sales;
"""
with engine.begin() as conn:
    df_null = pd.read_sql(null_check_query, conn)

total_rows = df_null.loc[0, "total_rows"]
non_null = df_null.loc[0, "non_null_amounts"]
nulls = df_null.loc[0, "null_amounts"]

print(f"🧮 Total rows: {total_rows}")
print(f"✅ Non-null amounts: {non_null}")
print(f"❌ Null amounts: {nulls}")

if nulls == 0:
    print("🎯 All payment records clean — no missing amounts!")
else:
    print("⚠️ Warning: Some records missing amounts. Check joins or data quality!")

print("🎉 Gold Layer successfully built and verified!")
