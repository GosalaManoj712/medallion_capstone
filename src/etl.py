import subprocess  # Allows running other Python scripts from this script
import sys         # For command-line arguments and exiting the program
from datetime import datetime  # To get current date and time for logs
import logging     # For logging messages to a file

# -----------------------------------
# Logging setup
# -----------------------------------
logging.basicConfig(
    # Log file with timestamp to keep each run separate
    filename=f"logs/etl_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log",
    level=logging.INFO,  # Log INFO and above (INFO, WARNING, ERROR, CRITICAL)
    format="%(asctime)s - %(levelname)s - %(message)s",  # Show timestamp, level, message
)

# Log the start of the ETL pipeline
logging.info("🚀 ETL Pipeline Started")

# -----------------------------------
# Step function to run individual ETL scripts
# -----------------------------------
def run_step(script_name):
    logging.info(f"▶️ Running {script_name} ...")  # Log which script is starting
    try:
        # Run the script located in src/ using the current Python interpreter
        subprocess.run([sys.executable, f"src/{script_name}"], check=True)
        logging.info(f"✅ {script_name} completed successfully.")  # Log success
    except subprocess.CalledProcessError as e:
        logging.error(f"❌ {script_name} failed: {e}")  # Log error if script fails
        sys.exit(1)  # Stop the pipeline immediately

# -----------------------------------
# Command-line argument handling
# -----------------------------------
if len(sys.argv) < 2:
    print("Usage: python src/etl.py [extract|silver|gold|all]")
    sys.exit(1)  # Exit if no argument provided

step = sys.argv[1]  # Get the step argument from command line

# Run the appropriate ETL script(s) based on the argument
if step == "extract":
    run_step("load_bronze.py")  # Only extract data (bronze layer)
elif step == "silver":
    run_step("build_silver.py")  # Only build silver layer
elif step == "gold":
    run_step("build_gold.py")    # Only build gold layer
elif step == "all":
    # Run all layers sequentially: bronze → silver → gold
    run_step("load_bronze.py")
    run_step("build_silver.py")
    run_step("build_gold.py")
else:
    print("Invalid step. Use one of: extract, silver, gold, all")
    sys.exit(1)  # Exit if invalid argument provided

# Log the completion of the ETL pipeline
logging.info("🎯 ETL Pipeline Completed")
print("✅ ETL Pipeline Completed Successfully!")
