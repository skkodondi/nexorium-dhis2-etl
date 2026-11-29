
# Import Pandas for data transformation.
import pandas as pd

# Import Path for file extension detection.
from pathlib import Path

# Import SQLAlchemy for PostgreSQL operations.
from sqlalchemy import text

# Import existing CSV and Excel connectors.
from connectors.files import read_csv, read_excel

# Import the PostgreSQL warehouse connection.
from database.connection import warehouse_engine

# Import the existing audit logging function.
from database.repository import log_run


def run_file_pipeline(file_path):
    """Extract, validate, load and audit CSV or Excel data."""

    # Identify the source file and its extension.
    file_path = Path(file_path)
    extension = file_path.suffix.lower()

    # Select the appropriate staging table.
    table_map = {
        ".csv": "demo_health_facility_monthly",
        ".xlsx": "demo_excel_health_facility_monthly",
        ".xls": "demo_excel_health_facility_monthly"
    }

    # Reject unsupported file types.
    if extension not in table_map:
        raise ValueError("Supported formats are CSV and Excel.")

    # Identify the source and staging table.
    source_name = f"health_facility_{extension[1:]}"
    table_name = table_map[extension]

    # Create the warehouse connection.
    engine = warehouse_engine()

    # Initialise pipeline counters.
    records_read = 0
    records_loaded = 0
    records_invalid = 0

    try:
        # STEP 1: EXTRACT
        # Read the file using the existing connector.
        if extension == ".csv":
            df = read_csv(str(file_path))
        else:
            df = read_excel(str(file_path))

        # Count extracted records.
        records_read = len(df)

        # STEP 2: TRANSFORM
        # Standardise column names.
        df.columns = [
            str(column).strip().lower().replace(" ", "_")
            for column in df.columns
        ]

        # Define the required columns.
        required_columns = [
            "facility_id", "facility_name", "region",
            "reporting_month", "population", "tb_cases",
            "hiv_tests", "positive_results"
        ]

        # Check for missing columns.
        missing_columns = [
            column for column in required_columns
            if column not in df.columns
        ]

        # Stop if required columns are missing.
        if missing_columns:
            raise ValueError(
                f"Missing required columns: {missing_columns}"
            )

        # Clean text fields.
        for column in ["facility_id", "facility_name", "region"]:
            df[column] = df[column].astype("string").str.strip()

        # Standardise reporting periods.
        df["reporting_month"] = (
            df["reporting_month"].astype("string").str.strip()
        )

        # Convert YYYY-MM into YYYYMM when necessary.
        df["reporting_month"] = df["reporting_month"].str.replace(
            r"^(\d{4})-(0[1-9]|1[0-2])$",
            r"\1\2",
            regex=True
        )

        # Convert numerical fields.
        numeric_columns = [
            "population", "tb_cases", "hiv_tests", "positive_results"
        ]

        for column in numeric_columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")

        # STEP 3: VALIDATE
        # Check that mandatory fields are populated.
        valid_mask = df[required_columns].notna().all(axis=1)

        # Reject blank facility details.
        for column in ["facility_id", "facility_name", "region"]:
            valid_mask &= df[column].str.strip().ne("")

        # Validate reporting month and calendar month.
        valid_period = df["reporting_month"].str.fullmatch(
            r"\d{4}(0[1-9]|1[0-2])", na=False
        )
        valid_mask &= valid_period

        # Reject negative numeric values.
        valid_mask &= df[numeric_columns].ge(0).all(axis=1)

        # Validate HIV positive results.
        valid_mask &= (
            df["positive_results"] <= df["hiv_tests"]
        )

        # Retain only valid records.
        valid_df = df.loc[valid_mask, required_columns].copy()

        # Calculate rejected records.
        records_invalid = records_read - len(valid_df)

        # STEP 4: LOAD
        # Define the shared staging table structure.
        create_table_sql = f"""
        CREATE TABLE IF NOT EXISTS staging.{table_name} (
            facility_id TEXT NOT NULL,
            facility_name TEXT NOT NULL,
            region TEXT NOT NULL,
            reporting_month CHAR(6) NOT NULL,
            population BIGINT NOT NULL,
            tb_cases INTEGER NOT NULL,
            hiv_tests INTEGER NOT NULL,
            positive_results INTEGER NOT NULL,
            loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (facility_id, reporting_month)
        );
        """

        # Define duplicate-safe loading.
        insert_sql = f"""
        INSERT INTO staging.{table_name} (
            facility_id, facility_name, region, reporting_month,
            population, tb_cases, hiv_tests, positive_results
        )
        VALUES (
            :facility_id, :facility_name, :region, :reporting_month,
            :population, :tb_cases, :hiv_tests, :positive_results
        )
        ON CONFLICT (facility_id, reporting_month) DO NOTHING;
        """

        # Create the table and insert valid records.
        with engine.begin() as connection:
            connection.execute(text(create_table_sql))

            if not valid_df.empty:
                result = connection.execute(
                    text(insert_sql),
                    valid_df.to_dict(orient="records")
                )
                records_loaded = result.rowcount

        # STEP 5: AUDIT SUCCESS
        # Record the execution in the audit table.
        log_run(
            engine,
            source_name,
            "file_to_staging",
            "success",
            records_read,
            records_loaded,
            details={
                "source_file": str(file_path),
                "records_invalid": records_invalid,
                "staging_table": table_name
            }
        )

        # Return the pipeline summary.
        return {
            "status": "success",
            "source_type": extension,
            "records_read": records_read,
            "records_loaded": records_loaded,
            "records_invalid": records_invalid,
            "records_skipped": len(valid_df) - records_loaded,
            "audit_logged": True
        }

    except Exception as exc:
        # Record pipeline failure.
        log_run(
            engine,
            source_name,
            "file_to_staging",
            "failed",
            records_read,
            records_loaded,
            details={
                "error": str(exc),
                "source_file": str(file_path),
                "records_invalid": records_invalid
            }
        )

        # Return the error to the caller.
        raise

    finally:
        # Release database connections.
        engine.dispose()
