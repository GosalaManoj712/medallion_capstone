import pandas as pd
from sqlalchemy import create_engine, text
from datetime import datetime
import re, yaml

# ------------------------
# CONFIG
# ------------------------
cfg = yaml.safe_load(open("config/db_config.yaml"))
DB_URL = f"postgresql+psycopg2://{cfg['user']}:{cfg['password']}@{cfg['host']}:{cfg['port']}/{cfg['database']}"
engine = create_engine(DB_URL)

BRONZE_SCHEMA = "bronze"
SILVER_SCHEMA = "silver"
AUDIT_SCHEMA = "audit"
DQ_TABLE = "silver_dq_log"

TABLES = ["customers", "products", "orders", "order_items", "payments"]

# ------------------------
# HELPERS
# ------------------------
def sanitize_columns(df):
    df.columns = [re.sub(r'\s+', '_', col.strip()) for col in df.columns]
    return df

def log_dq(table, check, failed_rows):
    """Log DQ check results"""
    df = pd.DataFrame([{
        "table_name": f"{SILVER_SCHEMA}.{table}",
        "dq_check": check,
        "failed_rows": failed_rows,
        "timestamp": datetime.now()
    }])
    with engine.begin() as conn:
        df.to_sql(DQ_TABLE, conn, schema=AUDIT_SCHEMA, if_exists="append", index=False)

# ------------------------
# ENSURE SCHEMAS / DQ TABLE
# ------------------------
with engine.begin() as conn:
    conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SILVER_SCHEMA}"))
    conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {AUDIT_SCHEMA}"))
    conn.execute(text(f"""
        CREATE TABLE IF NOT EXISTS {AUDIT_SCHEMA}.{DQ_TABLE} (
            table_name TEXT,
            dq_check TEXT,
            failed_rows BIGINT,
            timestamp TIMESTAMP
        )
    """))

# ------------------------
# LOAD + CLEAN + VALIDATE
# ------------------------
for table in TABLES:
    print(f"\n--- Processing {table} ---")
    try:
        # Load Bronze table
        df = pd.read_sql(f"SELECT * FROM {BRONZE_SCHEMA}.{table}", engine)
        df = sanitize_columns(df)

        initial_rows = len(df)

        # ------------------------
        # Cleaning rules per table
        # ------------------------
        if table == "customers":
            df = df.drop_duplicates(subset=["customer_id"])
            # Validate email
            valid_email = df['email'].str.contains(r"^[\w\.-]+@[\w\.-]+\.\w+$", na=False)
            invalid_email_rows = (~valid_email).sum()
            log_dq(table, "valid_email_check", invalid_email_rows)
            df = df[valid_email]

        elif table == "products":
            df = df.drop_duplicates(subset=["product_id"])
            df = df[df['price'] > 0]
            df['category'] = df['category'].str.upper()

        elif table == "orders":
            df = df.drop_duplicates(subset=["order_id"])
            # FK check: customer_id exists in customers
            customers = pd.read_sql(f"SELECT customer_id FROM {SILVER_SCHEMA}.customers", engine)
            df = df[df['customer_id'].isin(customers['customer_id'])]
        
        elif table == "order_items":
                    # Determine PK column dynamically
            pk_col = "order_item_id" if "order_item_id" in df.columns else df.columns[0]
            df = df.drop_duplicates(subset=[pk_col])
            
            # FK check: order_id exists in silver.orders
            orders = pd.read_sql(f"SELECT order_id FROM {SILVER_SCHEMA}.orders", engine)
            df = df[df['order_id'].isin(orders['order_id'])]
    
            # Quantity positive check
            if "quantity" in df.columns:
                df = df[df['quantity'] > 0]


        elif table == "payments":
            df = df.drop_duplicates(subset=["payment_id"])
            orders = pd.read_sql(f"SELECT order_id FROM {SILVER_SCHEMA}.orders", engine)
            df = df[df['order_id'].isin(orders['order_id'])]
            df = df[df['amount'] > 0]

        # ------------------------
        # Load cleaned data into Silver
        # ------------------------
        with engine.begin() as conn:
            df.to_sql(table, conn, schema=SILVER_SCHEMA, if_exists="replace", index=False)

        print(f"✅ {table}: {initial_rows} → {len(df)} rows after cleaning")

    except Exception as e:
        print(f"❌ Failed processing {table}: {e}")
