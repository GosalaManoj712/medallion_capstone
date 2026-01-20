import schedule      # Library to schedule periodic tasks
import time          # To pause the loop while waiting for scheduled tasks
from datetime import datetime  # For timestamped logs
import subprocess    # To run other Python scripts
import sys           # To handle system exit
import logging       # For logging events

# -----------------------------------
# Logging setup
# -----------------------------------
logging.basicConfig(
    # Create a log file with timestamp in logs/ folder
    filename=f"logs/etl_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log",
    level=logging.INFO,  # Log INFO and above
    format="%(asctime)s - %(levelname)s - %(message)s",  # Show timestamp, level, message
)

# -----------------------------------
# Function to run individual ETL steps
# -----------------------------------
def run_step(script_name):
    logging.info(f"▶️ Running {script_name} ...")  # Log start of script
    try:
        # Run the script using the current Python interpreter
        subprocess.run([sys.executable, f"src/{script_name}"], check=True)
        logging.info(f"✅ {script_name} completed successfully.")  # Log success
    except subprocess.CalledProcessError as e:
        logging.error(f"❌ {script_name} failed: {e}")  # Log error if script fails
        sys.exit(1)  # Stop the pipeline if any step fails

# -----------------------------------
# Function to run the full ETL pipeline
# -----------------------------------
def run_etl():
    logging.info("🚀 ETL Pipeline Started Automatically")  # Log pipeline start
    # Run all ETL steps sequentially
    run_step("load_bronze.py")
    run_step("build_silver.py")
    run_step("build_gold.py")
    logging.info("🎯 ETL Pipeline Completed")  # Log completion

# -----------------------------------
# Scheduler setup
# -----------------------------------
schedule.every().day.at("02:00").do(run_etl)  # Schedule ETL to run daily at 2 AM

print("✅ Scheduler started. Waiting for next run...")

# -----------------------------------
# Infinite loop to keep the scheduler running
# -----------------------------------
while True:
    schedule.run_pending()  # Check if any scheduled task is due
    time.sleep(60)          # Wait 60 seconds before checking again
