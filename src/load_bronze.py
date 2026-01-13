import pandas as pd
import hashlib
from sqlalchemy import create_engine, text
from datetime import datetime
import os, re, yaml

# ------------------------
# CONFIG
# ------------------------
cfg = yaml.safe_load(open("config/db_config.yaml"))
DB_URL = f"postgresql+psycopg2://{cfg['user']}:{cfg['password']}@{cfg['host']}:{cfg['port']}/{cfg['database']}"
engine = create_engine(DB_URL)

BRONZE_DIR = "bronze_inputs"
BRONZE_SCHEMA = "bronze"
AUDIT_SCHEMA = "audit"
AUDIT_TABLE = "bronze_load_log"

# Mapping CSV files → Bronze table names
TABLE_MAP = {
    "customers.csv": "customers",
    "products.csv": "products",
    "orders.csv": "orders",
    "order_items.csv": "order_items",
    "payments.csv": "payments"
}

LOAD_ORDER = list(TABLE_MAP.keys())  # define loading order

# ------------------------
# HELPERS
# ------------------------
def sanitize_columns(df):
    """Clean column names for SQL compatibility."""
    df.columns = [re.sub(r'\s+', '_', col.strip()) for col in df.columns]
    return df

def calculate_checksum(file_path):
    """Generate MD5 checksum for file integrity."""
    with open(file_path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()

def log_audit(table, file, rows, checksum, status):
    """Write load details into the audit log table."""
    audit_df = pd.DataFrame([{
        "table_name": f"{BRONZE_SCHEMA}.{table}",
        "file_name": file,
        "row_count": rows,
        "checksum": checksum,
        "status": status,
        "load_timestamp": datetime.now()
    }])
    with engine.begin() as conn:
        audit_df.to_sql(AUDIT_TABLE, conn, schema=AUDIT_SCHEMA, if_exists="append", index=False)

# ------------------------
# ENSURE SCHEMAS EXIST
# ------------------------
with engine.begin() as conn:
    conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {BRONZE_SCHEMA}"))
    conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {AUDIT_SCHEMA}"))
    conn.execute(text(f"""
        CREATE TABLE IF NOT EXISTS {AUDIT_SCHEMA}.{AUDIT_TABLE} (
            table_name TEXT,
            file_name TEXT,
            row_count BIGINT,
            checksum TEXT,
            status TEXT,
            load_timestamp TIMESTAMP
        )
    """))

# ------------------------
# LOAD CSVs → BRONZE
# ------------------------
for file_name in LOAD_ORDER:
    table_name = TABLE_MAP[file_name]
    file_path = os.path.join(BRONZE_DIR, file_name)

    if not os.path.exists(file_path):
        print(f"❌ File not found: {file_path}")
        log_audit(table_name, file_name, 0, None, "file_not_found")
        continue

    try:
        # Read and sanitize CSV
        df = sanitize_columns(pd.read_csv(file_path))
        row_count = len(df)
        checksum = calculate_checksum(file_path)

        # Load to PostgreSQL (auto-create/replace table)
        with engine.begin() as conn:
            df.to_sql(
                table_name,
                conn,
                schema=BRONZE_SCHEMA,
                if_exists="replace",
                index=False
            )

        log_audit(table_name, file_name, row_count, checksum, "success")
        print(f"✅ Loaded {file_name} → {BRONZE_SCHEMA}.{table_name} ({row_count} rows)")

    except Exception as e:
        print(f"❌ Failed to load {file_name} → {BRONZE_SCHEMA}.{table_name} | Error: {e}")
        log_audit(table_name, file_name, 0, None, "failed")

print("\n🎉 Bronze Layer Load Complete! Check your PostgreSQL 'bronze' schema and 'audit.bronze_load_log' for details.")
