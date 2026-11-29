
# Import operating system utilities for environment variables
import os

# Import UTC timestamp utilities for audit logging
from datetime import datetime, timezone

# Import Pandas for DataFrame validation
import pandas as pd

# Import DHIS2 client for source extraction
from connectors.dhis2 import DHIS2Client

# Import PostgreSQL connection factory
from database.connection import warehouse_engine

# Import permanent repository functions
from database.repository import (
    load_dhis2_records_safely,
    log_run
)

# Import environment configuration utilities
from dotenv import load_dotenv


def run_dhis2_pipeline(
    dataset_id,
    period,
    organisation_unit_id,
    include_children=True,
    engine=None,
    client=None
):
    """
    Execute the complete DHIS2 extraction and loading pipeline.

    Parameters:
        dataset_id: DHIS2 dataset identifier.
        period: Reporting period, e.g. 202501.
        organisation_unit_id: Root or individual organisation unit ID.
        include_children: Whether to include child organisation units.
        engine: Optional SQLAlchemy engine.
        client: Optional authenticated DHIS2 client.

    Returns:
        Dictionary containing extraction, validation,
        loading and audit results.
    """

    # STEP 1: Load environment configuration from the project .env file
    load_dotenv(
        os.path.join(os.path.dirname(__file__), "..", ".env"),
        override=True
    )

    # STEP 2: Initialise the PostgreSQL engine if one was not supplied
    if engine is None:
        engine = warehouse_engine()

    # STEP 3: Initialise the DHIS2 client if one was not supplied
    if client is None:
        client = DHIS2Client(
            base_url=os.getenv("DHIS2_BASE_URL"),
            username=os.getenv("DHIS2_USERNAME"),
            password=os.getenv("DHIS2_PASSWORD")
        )

    # STEP 4: Initialise counters for audit reporting
    records_read = 0
    records_loaded = 0
    records_invalid = 0

    # STEP 5: Define the operation name for audit history
    operation = "dhis2_etl_pipeline"

    # Capture the actual pipeline start time in UTC
    started_at = datetime.now(timezone.utc)

    try:

        # STEP 6: Extract data values from DHIS2
        extracted_df = client.extract_data_value_set(
            dataset_id=dataset_id,
            period=period,
            organisation_unit_id=organisation_unit_id,
            include_children=include_children
        )

        # Record the number of observations retrieved
        records_read = len(extracted_df)

        # STEP 7: Check whether the extraction returned any observations
        if extracted_df.empty:

            # Record a successful extraction with zero records
            log_run(
                engine=engine,
                source_name="dhis2",
                operation=operation,
                status="success",
                records_read=0,
                records_loaded=0,
                details={
                    "dataset_id": dataset_id,
                    "period": period,
                    "message": "No data values returned"
                }
            )

            return {
                "status": "success",
                "dataset_id": dataset_id,
                "period": period,
                "records_read": 0,
                "records_valid": 0,
                "records_invalid": 0,
                "records_loaded": 0,
                "records_skipped": 0
            }

        # STEP 8: Define the required extraction fields
        required_columns = [
            "dataset_id",
            "period",
            "organisation_unit_id",
            "data_element_id",
            "category_option_combo_id",
            "value"
        ]

        # Check that all required columns exist
        missing_columns = [
            column for column in required_columns
            if column not in extracted_df.columns
        ]

        if missing_columns:
            raise ValueError(
                f"Missing required extraction columns: {missing_columns}"
            )

        # STEP 9: Create a clean copy of the extracted observations
        clean_df = extracted_df.copy()

        # Ensure dataset and period match the requested parameters
        if not clean_df["dataset_id"].astype(str).eq(str(dataset_id)).all():
            raise ValueError("Extracted dataset ID does not match the request.")

        if not clean_df["period"].astype(str).eq(str(period)).all():
            raise ValueError("Extracted reporting period does not match the request.")

        # STEP 10: Check required business key values
        for column in required_columns:
            if clean_df[column].isna().any():
                raise ValueError(
                    f"Missing values found in required field: {column}"
                )

        # STEP 11: Validate numeric values
        numeric_values = pd.to_numeric(
            clean_df["value"],
            errors="coerce"
        )

        valid_mask = numeric_values.notna()

        # Count records with invalid numeric values
        records_invalid = int((~valid_mask).sum())

        # Keep only records with valid numeric values
        clean_df = clean_df.loc[valid_mask].copy()

        # Standardise numeric values
        clean_df["value"] = numeric_values.loc[valid_mask]

        # STEP 12: Validate the five-part business key
        business_key = [
            "dataset_id",
            "period",
            "organisation_unit_id",
            "data_element_id",
            "category_option_combo_id"
        ]

        duplicate_count = int(
            clean_df.duplicated(subset=business_key).sum()
        )

        # Reject duplicate business keys within the incoming extraction
        if duplicate_count:
            raise ValueError(
                f"Found {duplicate_count} duplicate business keys."
            )

        # STEP 13: Convert Pandas missing values into Python None
        # This ensures that missing optional fields become JSON null.
        clean_df = clean_df.astype(object).where(
            pd.notna(clean_df),
            None
        )

        # Record the number of valid observations
        records_valid = len(clean_df)

        # STEP 14: Load records using the permanent duplicate-safe loader
        load_result = load_dhis2_records_safely(
            engine,
            clean_df
        )

        # Record how many new observations were inserted
        records_loaded = load_result["inserted"]

        # STEP 15: Record successful execution in the audit table
        log_run(
            engine=engine,
            source_name="dhis2",
            operation=operation,
            status="success",
            records_read=records_read,
            records_loaded=records_loaded,
            started_at=started_at,
            finished_at=datetime.now(timezone.utc),
            details={
                "dataset_id": dataset_id,
                "period": period,
                "organisation_unit_id": organisation_unit_id,
                "include_children": include_children,
                "records_valid": records_valid,
                "records_invalid": records_invalid,
                "records_inserted": load_result["inserted"],
                "records_skipped": load_result["skipped"],
                "duplicate_keys": duplicate_count
            }
        )

        # STEP 16: Return the complete pipeline execution summary
        return {
            "status": "success",
            "dataset_id": dataset_id,
            "period": period,
            "records_read": records_read,
            "records_valid": records_valid,
            "records_invalid": records_invalid,
            "records_loaded": load_result["inserted"],
            "records_skipped": load_result["skipped"],
            "audit_logged": True
        }

    except Exception as error:

        # STEP 17: Record the failed execution in the audit table
        # Do not expose credentials or sensitive connection details.
        try:
            log_run(
                engine=engine,
                source_name="dhis2",
                operation=operation,
                status="failed",
                records_read=records_read,
                records_loaded=records_loaded,
                started_at=started_at,
                finished_at=datetime.now(timezone.utc),
                details={
                    "dataset_id": dataset_id,
                    "period": period,
                    "error_type": type(error).__name__,
                    "error_message": str(error)
                }
            )

        except Exception as audit_error:

            # Report audit failure without hiding the original error
            print(
                "WARNING: Failed to write failure audit:",
                type(audit_error).__name__
            )

        # Re-raise the original exception for the caller
        raise
