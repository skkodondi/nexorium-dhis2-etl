
# Import Pandas for extraction and data transformation.
import pandas as pd

# Import SQLAlchemy for PostgreSQL operations.
from sqlalchemy import text

# Import the existing project CSV connector.
from connectors.files import read_csv

# Import the existing warehouse connection function.
from database.connection import warehouse_engine

# Import the existing audit logging function.
from database.repository import log_run


def run_csv_pipeline(file_path):
    """Extract, validate, load and audit a healthcare CSV dataset."""

    # Record the source name for warehouse and audit tracking.
    source_name = "health_facility_csv"

    # Create a connection to the PostgreSQL warehouse.
    engine = warehouse_engine()

    # Initialise pipeline counters.
    records_read = 0
    records_loaded = 0
    records_invalid = 0

    try:
        # STEP 1: EXTRACT
        # Read the CSV using the existing project connector.
        df = read_csv(str(file_path))

        # Record the number of extracted records.
        records_read = len(df)

        # STEP 2: TRANSFORM
        # Create a separate working copy of the extracted data.
        df.columns = [
            str(column).strip().lower().replace(" ", "_")
            for column in df.columns
        ]

        # Define the mandatory dataset columns.
        required_columns = [
            "facility_id",
            "facility_name",
            "region",
            "reporting_month",
            "population",
            "tb_cases",
            "hiv_tests",
            "positive_results"
        ]

        # Check that all mandatory columns are available.
        missing_columns = [
            column for column in required_columns
            if column not in df.columns
        ]

        # Stop the pipeline if required columns are missing.
        if missing_columns:
            raise ValueError(
                f"Missing required columns: {missing_columns}"
            )

        # Clean the facility and region text fields.
        for column in ["facility_id", "facility_name", "region"]:
            df[column] = df[column].astype("string").str.strip()

        # Standardise reporting periods.
        df["reporting_month"] = (
            df["reporting_month"].astype("string").str.strip()
        )

        # Convert the numerical measures into numeric values.
        numeric_columns = [
            "population",
            "tb_cases",
            "hiv_tests",
            "positive_results"
        ]

        for column in numeric_columns:
            df[column] = pd.to_numeric(
                df[column], errors="coerce"
            )

        # STEP 3: VALIDATE
        # Identify missing mandatory values.
        valid_mask = df[required_columns].notna().all(axis=1)

        # Require non-empty facility identifiers and descriptions.
        for column in ["facility_id", "facility_name", "region"]:
            valid_mask &= df[column].str.strip().ne("")

        # Require reporting periods in YYYYMM format with valid months.
        valid_period = df["reporting_month"].str.fullmatch(
            r"\d{4}(0[1-9]|1[0-2])", na=False
        )
        valid_mask &= valid_period

        # Reject negative numerical measures.
        valid_mask &= df[numeric_columns].ge(0).all(axis=1)

        # Reject positive results exceeding the number of HIV tests.
        valid_mask &= (
            df["positive_results"] <= df["hiv_tests"]
        )

        # Separate accepted records from rejected records.
        valid_df = df.loc[valid_mask, required_columns].copy()

        # Calculate the number of rejected records.
        records_invalid = records_read - len(valid_df)

        # STEP 4: LOAD
        # Define the dedicated PostgreSQL staging table.
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS staging.demo_health_facility_monthly (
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

        # Define an insert statement with duplicate protection.
        insert_sql = """
        INSERT INTO staging.demo_health_facility_monthly (
            facility_id,
            facility_name,
            region,
            reporting_month,
            population,
            tb_cases,
            hiv_tests,
            positive_results
        )
        VALUES (
            :facility_id,
            :facility_name,
            :region,
            :reporting_month,
            :population,
            :tb_cases,
            :hiv_tests,
            :positive_results
        )
        ON CONFLICT (facility_id, reporting_month) DO NOTHING;
        """

        # Open a transaction for table creation and record loading.
        with engine.begin() as connection:

            # Ensure the demonstration table exists.
            connection.execute(text(create_table_sql))

            # Load only records that passed validation.
            if not valid_df.empty:
                result = connection.execute(
                    text(insert_sql),
                    valid_df.to_dict(orient="records")
                )

                # Capture the number of newly inserted records.
                records_loaded = result.rowcount

        # STEP 5: AUDIT SUCCESS
        # Record the successful pipeline execution.
        log_run(
            engine,
            source_name,
            "csv_to_staging",
            "success",
            records_read,
            records_loaded,
            details={
                "records_invalid": records_invalid,
                "source_file": str(file_path)
            }
        )

        # Return a summary of the completed pipeline.
        return {
            "status": "success",
            "records_read": records_read,
            "records_loaded": records_loaded,
            "records_invalid": records_invalid,
            "records_skipped": len(valid_df) - records_loaded,
            "audit_logged": True
        }

    except Exception as exc:

        # STEP 6: AUDIT FAILURE
        # Record the failure and its explanation.
        log_run(
            engine,
            source_name,
            "csv_to_staging",
            "failed",
            records_read,
            records_loaded,
            details={
                "error": str(exc),
                "records_invalid": records_invalid,
                "source_file": str(file_path)
            }
        )

        # Pass the original error to the calling application.
        raise

    finally:
        # Release database connections.
        engine.dispose()
