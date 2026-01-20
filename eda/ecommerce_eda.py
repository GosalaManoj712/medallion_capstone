# -----------------------------
# E-Commerce EDA (Silver Layer)
# -----------------------------

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine

# Connect to PostgreSQL
engine = create_engine("postgresql+psycopg2://postgres:root@localhost:5432/medallion_capstone")

# Load Silver Tables
customers = pd.read_sql("SELECT * FROM silver.customers", engine)
products = pd.read_sql("SELECT * FROM silver.products", engine)
orders = pd.read_sql("SELECT * FROM silver.orders", engine)
order_items = pd.read_sql("SELECT * FROM silver.order_items", engine)
payments = pd.read_sql("SELECT * FROM silver.payments", engine)

# -----------------------------
# 1️⃣ BASIC EXPLORATION
# -----------------------------
print(customers.info())
print(orders.describe())
print(products.head())

# Missing values
missing_summary = {tbl: df.isnull().sum().sum() for tbl, df in {
    'customers': customers,
    'products': products,
    'orders': orders,
    'order_items': order_items,
    'payments': payments
}.items()}
print("Missing values:", missing_summary)

# -----------------------------
# 2️⃣ REVENUE DISTRIBUTION
# -----------------------------
revenue = payments['amount'].sum()
print(f"Total Revenue: ₹{revenue:,.2f}")

plt.figure(figsize=(8,5))
sns.histplot(payments['amount'], bins=50, color='teal', kde=True)
plt.title("Payment Amount Distribution")
plt.xlabel("Amount")
plt.ylabel("Frequency")
plt.show()

# -----------------------------
# 3️⃣ TOP CATEGORIES & PRODUCTS
# -----------------------------
category_sales = order_items.merge(products, on='product_id').groupby('category')['price'].sum().sort_values(ascending=False).head(10)
category_sales.plot(kind='bar', color='orange', title="Top 10 Categories by Revenue")

# -----------------------------
# 4️⃣ CUSTOMER BEHAVIOR
# -----------------------------
customer_orders = orders.groupby('customer_id')['order_id'].nunique().reset_index(name='order_count')
sns.histplot(customer_orders['order_count'], bins=20, color='green')
plt.title("Customer Order Frequency Distribution")
plt.show()

# -----------------------------
# 5️⃣ TIME TREND ANALYSIS
# -----------------------------
orders['order_date'] = pd.to_datetime(orders['order_date'])
monthly_sales = payments.merge(orders, on='order_id')
monthly_sales['month'] = monthly_sales['order_date'].dt.to_period('M')
monthly_trend = monthly_sales.groupby('month')['amount'].sum()

monthly_trend.plot(kind='line', figsize=(10,5), color='blue', marker='o', title="Monthly Revenue Trend")
plt.ylabel("Revenue (₹)")
plt.show()

# -----------------------------
# 6️⃣ CORRELATIONS
# -----------------------------
numeric_cols = payments.select_dtypes('number')
sns.heatmap(numeric_cols.corr(), annot=True, cmap='coolwarm')
plt.title("Correlation Heatmap")
plt.show()

print("✅ EDA Completed Successfully!")
