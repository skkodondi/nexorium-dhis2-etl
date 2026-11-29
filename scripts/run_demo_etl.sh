#!/bin/bash

# Define the project directory.
PROJECT_DIR="/home/kojuka/bigdata-lab/dhis2_integration"

# Define the verified Python environment.
PYTHON="/home/kojuka/bigdata-lab/.venv-bigdata/bin/python"

# Define the execution log file.
LOG_FILE="$PROJECT_DIR/logs/automated_etl.log"

# Move into the project directory.
cd "$PROJECT_DIR" || exit 1

# Record the beginning of the overall ETL execution.
echo "========================================" >> "$LOG_FILE"
echo "ETL STARTED: $(date)" >> "$LOG_FILE"

# Function to execute one configured data source.
run_source() {
    SOURCE_NAME="$1"

    # Record the individual pipeline start time.
    echo "SOURCE STARTED: $SOURCE_NAME - $(date)" >> "$LOG_FILE"

    # Execute the existing central ETL runner.
    "$PYTHON" main.py run-source --source "$SOURCE_NAME" >> "$LOG_FILE" 2>&1

    # Capture the execution result.
    EXIT_CODE=$?

    # Record the pipeline execution status.
    if [ "$EXIT_CODE" -eq 0 ]; then
        echo "SUCCESS: $SOURCE_NAME" >> "$LOG_FILE"
    else
        echo "FAILED: $SOURCE_NAME (Exit code: $EXIT_CODE)" >> "$LOG_FILE"
    fi

    # Record the individual pipeline finish time.
    echo "ETL FINISHED: $(date)" >> "$LOG_FILE"
}

# Execute the three demonstration pipelines.
run_source "demo_health_csv"
run_source "demo_health_excel"
run_source "demo_rest_api"

# Record the end of the overall ETL execution.
echo "ALL PIPELINES FINISHED: $(date)" >> "$LOG_FILE"
