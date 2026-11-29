
# Import JSON utilities for PostgreSQL JSONB storage
import json

# Import date and time utilities for audit timestamps
from datetime import datetime, timezone

# Import Pandas for handling missing values in extracted data
import pandas as pd

# Import SQLAlchemy SQL execution utility
from sqlalchemy import text


# Define database schemas and tables used by the integration project
DDL = """
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE IF NOT EXISTS raw.integration_records (
    integration_record_id BIGSERIAL PRIMARY KEY,
    source_name TEXT NOT NULL,
    record_json JSONB NOT NULL,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit.integration_runs (
    run_id BIGSERIAL PRIMARY KEY,
    source_name TEXT NOT NULL,
    operation TEXT NOT NULL,
    status TEXT NOT NULL,
    records_read INTEGER NOT NULL DEFAULT 0,
    records_loaded INTEGER NOT NULL DEFAULT 0,
    details JSONB,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);
"""


def initialise(engine):
    """Create the required raw and audit schemas and tables."""

    # Execute each DDL statement inside one transaction
    with engine.begin() as conn:
        for statement in DDL.split(";"):
            if statement.strip():
                conn.execute(text(statement))


def save_raw_records(engine, source_name: str, records):
    """Append records to raw storage without duplicate checking."""

    # Convert Python dictionaries into JSON strings
    rows = [
        {
            "source_name": source_name,
            "record_json": json.dumps(row, default=str)
        }
        for row in records
    ]

    # Return zero if there are no records
    if not rows:
        return 0

    # Insert records inside a database transaction
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO raw.integration_records
                (source_name, record_json)
            VALUES
                (:source_name, CAST(:record_json AS jsonb))
        """), rows)

    return len(rows)


def load_dhis2_records_safely(engine, dataframe):
    """
    Insert new DHIS2 observations and skip existing observations.

    The five-part business key is:
    dataset_id, period, organisation_unit_id,
    data_element_id, category_option_combo_id.

    Returns a dictionary containing incoming, inserted and skipped counts.
    """

    # STEP 1: Define the five fields identifying each observation
    business_key_columns = [
        "dataset_id",
        "period",
        "organisation_unit_id",
        "data_element_id",
        "category_option_combo_id"
    ]

    # STEP 2: Check that all business key fields are present
    missing_columns = [
        column for column in business_key_columns
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required business key columns: {missing_columns}"
        )

    # STEP 3: Handle an empty extraction without accessing the database
    if dataframe.empty:
        return {
            "dataset_id": None,
            "period": None,
            "incoming": 0,
            "inserted": 0,
            "skipped": 0
        }

    # STEP 4: Copy the DataFrame to protect the original extraction
    clean_df = dataframe.copy()

    # Convert Pandas NaN and NA values into Python None
    # Python None will be stored as JSON null in PostgreSQL
    clean_df = clean_df.astype(object).where(
        pd.notna(clean_df),
        None
    )

    # STEP 5: Convert the DataFrame into a list of dictionaries
    incoming_records = clean_df.to_dict(orient="records")

    # STEP 6: Build unique business keys for incoming observations
    incoming_keys = set()

    for record in incoming_records:

        # Extract the five key values as strings
        key = tuple(
            str(record[column])
            for column in business_key_columns
        )

        # Reject observations with missing business key values
        if any(value in ("None", "nan", "<NA>") for value in key):
            raise ValueError(f"Invalid DHIS2 business key: {key}")

        incoming_keys.add(key)

    # Reject duplicate observations within the same extraction
    if len(incoming_keys) != len(incoming_records):
        raise ValueError(
            "Incoming extraction contains duplicate business keys."
        )

    # STEP 7: Confirm that the batch contains one dataset and period
    dataset_ids = set(clean_df["dataset_id"].astype(str))
    periods = set(clean_df["period"].astype(str))

    if len(dataset_ids) != 1 or len(periods) != 1:
        raise ValueError(
            "Process one dataset and one reporting period per load."
        )

    dataset_id = next(iter(dataset_ids))
    period = next(iter(periods))

    # STEP 8: Start a PostgreSQL transaction
    with engine.begin() as conn:

        # Retrieve existing DHIS2 observations for this dataset and period
        existing_rows = conn.execute(text("""
            SELECT record_json
            FROM raw.integration_records
            WHERE source_name = 'dhis2'
              AND record_json->>'dataset_id' = :dataset_id
              AND record_json->>'period' = :period
        """), {
            "dataset_id": dataset_id,
            "period": period
        }).fetchall()

        # Build a set of existing business keys
        existing_keys = set()

        for row in existing_rows:

            # PostgreSQL JSONB is returned as a Python dictionary
            stored_record = row.record_json

            # Extract the five identifying values
            key = tuple(
                str(stored_record.get(column))
                for column in business_key_columns
            )

            existing_keys.add(key)

        # STEP 9: Select only observations not already stored
        new_records = [
            record
            for record in incoming_records
            if tuple(
                str(record[column])
                for column in business_key_columns
            ) not in existing_keys
        ]

        # STEP 10: Convert new observations into valid JSON strings
        # allow_nan=False prevents invalid JSON NaN values
        insert_rows = [
            {
                "source_name": "dhis2",
                "record_json": json.dumps(
                    record,
                    allow_nan=False,
                    default=str
                )
            }
            for record in new_records
        ]

        # STEP 11: Insert new observations with database-level conflict protection
        # The conflict target matches the five-field partial unique index.
        inserted_count = 0

        if insert_rows:
            insert_sql = text("""
                INSERT INTO raw.integration_records
                    (source_name, record_json)
                VALUES
                    (:source_name, CAST(:record_json AS jsonb))
                ON CONFLICT (
                    (record_json->>'dataset_id'),
                    (record_json->>'period'),
                    (record_json->>'organisation_unit_id'),
                    (record_json->>'data_element_id'),
                    (record_json->>'category_option_combo_id')
                )
                WHERE source_name = 'dhis2'
                DO NOTHING
            """)

            # Execute each insert and count only rows PostgreSQL actually inserts.
            # A concurrent process may have inserted a record after our SELECT.
            for insert_row in insert_rows:
                result = conn.execute(insert_sql, insert_row)
                inserted_count += max(result.rowcount, 0)

    # STEP 12: Calculate the number of inserted and skipped records
    skipped_count = len(incoming_records) - inserted_count

    # Return a structured summary of the loading operation
    return {
        "dataset_id": dataset_id,
        "period": period,
        "incoming": len(incoming_records),
        "inserted": inserted_count,
        "skipped": skipped_count
    }


def log_run(
    engine,
    source_name,
    operation,
    status,
    records_read=0,
    records_loaded=0,
    details=None,
    started_at=None,
    finished_at=None
):
    """Record an integration run with explicit UTC timestamps."""

    # Generate timestamps when older callers do not supply them.
    if started_at is None:
        started_at = datetime.now(timezone.utc)

    if finished_at is None:
        finished_at = datetime.now(timezone.utc)

    # Require timezone-aware timestamps.
    if started_at.tzinfo is None or finished_at.tzinfo is None:
        raise ValueError("Audit timestamps must be timezone-aware.")

    # Ensure the finish time does not precede the start time.
    if finished_at < started_at:
        raise ValueError("finished_at cannot precede started_at.")

    # Insert the audit record within a database transaction.
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO audit.integration_runs
                (source_name, operation, status,
                 records_read, records_loaded, details,
                 started_at, finished_at)
            VALUES
                (:source_name, :operation, :status,
                 :records_read, :records_loaded,
                 CAST(:details AS jsonb),
                 :started_at, :finished_at)
        """), {
            "source_name": source_name,
            "operation": operation,
            "status": status,
            "records_read": records_read,
            "records_loaded": records_loaded,
            "details": json.dumps(details or {}, default=str),
            "started_at": started_at,
            "finished_at": finished_at
        })

