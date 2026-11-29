
import pandas as pd

# Import the three data-quality modules.
from etl.data_profiler import profile_dataframe
from etl.data_cleaner import clean_dataframe
from etl.data_validator import validate_dataframe


def run_generic_pipeline(df, source_name="uploaded_dataset", required_columns=None, dhis2_value_types=None):
    """
    Execute a generic data-quality and cleaning pipeline.

    This pipeline works with different dataset structures.
    It does not require health-specific columns.

    Processing stages:
    1. Preserve original data.
    2. Profile original data.
    3. Clean the data.
    4. Validate cleaned data.
    5. Produce an execution summary.

    No database records are inserted at this stage.
    """

    # Validate the input.
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if df.empty:
        raise ValueError("Cannot process an empty dataset.")

    # Keep an untouched copy for recovery and comparison.
    original_data = df.copy(deep=True)

    # -------------------------------------------------
    # STAGE 1: PROFILE THE ORIGINAL DATASET
    # -------------------------------------------------

    profile_result = profile_dataframe(
        original_data,
        dhis2_value_types=dhis2_value_types
    )

    # -------------------------------------------------
    # STAGE 2: CLEAN THE ORIGINAL DATASET
    # -------------------------------------------------

    cleaned_data, cleaning_report = clean_dataframe(
        original_data,
        dhis2_value_types=dhis2_value_types
    )

    # -------------------------------------------------
    # STAGE 3: VALIDATE THE CLEANED DATASET
    # -------------------------------------------------

    # Validate using the supplied required-field configuration.
    # None preserves the original all-columns validation behaviour.
    validation_result = validate_dataframe(
        cleaned_data,
        required_columns=required_columns,
        dhis2_value_types=dhis2_value_types
    )

    # -------------------------------------------------
    # STAGE 4: BUILD THE EXECUTION SUMMARY
    # -------------------------------------------------

    original_rows = len(original_data)
    cleaned_rows = len(cleaned_data)

    original_columns = len(original_data.columns)
    cleaned_columns = len(cleaned_data.columns)

    # Calculate records removed during cleaning.
    records_removed = original_rows - cleaned_rows

    # Determine whether human review is required.
    validation_passed = validation_result["summary"][
        "validation_passed"
    ]

    if validation_passed:
        pipeline_status = "ready_for_review"
    else:
        pipeline_status = "review_required"

    # Summarize the pipeline execution.
    summary = {
        "source_name": source_name,
        "pipeline_status": pipeline_status,
        "original_rows": original_rows,
        "cleaned_rows": cleaned_rows,
        "original_columns": original_columns,
        "cleaned_columns": cleaned_columns,
        "records_removed": records_removed,
        "profile_issues": len(profile_result["issues"]),
        "cleaning_actions": len(cleaning_report),
        "validation_issues": len(validation_result["issues"]),
        "validation_passed": validation_passed,
        "database_loaded": False
    }

    # -------------------------------------------------
    # STAGE 5: RETURN ALL PIPELINE RESULTS
    # -------------------------------------------------

    return {
        "summary": summary,

        # Keep the original dataset for recovery.
        "original_data": original_data,

        # Return the cleaned dataset for review.
        "cleaned_data": cleaned_data,

        # Return the detailed profiling findings.
        "profile": profile_result,

        # Return the cleaning activity report.
        "cleaning_report": cleaning_report,

        # Return the validation findings.
        "validation": validation_result
    }



def load_generic_results(engine, pipeline_result, source_name=None):
    """
    Save original records, cleaned records and quality reports
    into the generic PostgreSQL staging tables.

    All database writes occur in one transaction.
    """

    import json
    import pandas as pd
    from sqlalchemy import text

    # Retrieve the original and cleaned datasets.
    original_data = pipeline_result["original_data"]
    cleaned_data = pipeline_result["cleaned_data"]

    # Retrieve profiling, cleaning and validation results.
    profile = pipeline_result["profile"]
    cleaning_report = pipeline_result["cleaning_report"]
    validation = pipeline_result["validation"]
    summary = pipeline_result["summary"]

    # Use the supplied source name or the pipeline's source name.
    source_name = source_name or summary["source_name"]

    # Convert a DataFrame into JSON-compatible records.
    # Pandas converts missing values to JSON null and dates to ISO format.
    def dataframe_to_records(dataframe):
        return json.loads(
            dataframe.to_json(
                orient="records",
                date_format="iso",
                date_unit="us"
            )
        )

    # Prepare original and cleaned records.
    original_records = dataframe_to_records(original_data)
    cleaned_records = dataframe_to_records(cleaned_data)

    # Preserve the original and cleaned column names and data types.
    column_schema = {
        "original": [
            {
                "column": str(column),
                "data_type": str(original_data[column].dtype)
            }
            for column in original_data.columns
        ],
        "cleaned": [
            {
                "column": str(column),
                "data_type": str(cleaned_data[column].dtype)
            }
            for column in cleaned_data.columns
        ]
    }

    # Convert quality reports into JSON-compatible records.
    profile_issues = dataframe_to_records(profile["issues"])
    cleaning_actions = dataframe_to_records(cleaning_report)
    validation_issues = dataframe_to_records(validation["issues"])

    # Prepare the database execution summary.
    validation_summary = validation["summary"]

    # Insert the run and all associated records in one transaction.
    with engine.begin() as connection:

        # Create the ingestion run.
        result = connection.execute(
            text("""
                INSERT INTO staging.generic_ingestion_runs (
                    source_name,
                    pipeline_status,
                    original_rows,
                    cleaned_rows,
                    original_columns,
                    cleaned_columns,
                    database_loaded,
                    column_schema,
                    profile_summary,
                    profile_issues,
                    cleaning_report,
                    validation_summary,
                    validation_issues
                )
                VALUES (
                    :source_name,
                    :pipeline_status,
                    :original_rows,
                    :cleaned_rows,
                    :original_columns,
                    :cleaned_columns,
                    TRUE,
                    CAST(:column_schema AS JSONB),
                    CAST(:profile_summary AS JSONB),
                    CAST(:profile_issues AS JSONB),
                    CAST(:cleaning_report AS JSONB),
                    CAST(:validation_summary AS JSONB),
                    CAST(:validation_issues AS JSONB)
                )
                RETURNING ingestion_id;
            """),
            {
                "source_name": source_name,
                "pipeline_status": summary["pipeline_status"],
                "original_rows": len(original_data),
                "cleaned_rows": len(cleaned_data),
                "original_columns": len(original_data.columns),
                "cleaned_columns": len(cleaned_data.columns),
                "column_schema": json.dumps(column_schema),
                "profile_summary": json.dumps(profile["summary"], default=str),
                "profile_issues": json.dumps(profile_issues),
                "cleaning_report": json.dumps(cleaning_actions),
                "validation_summary": json.dumps(validation_summary, default=str),
                "validation_issues": json.dumps(validation_issues)
            }
        )

        # Retrieve the ID assigned to this ingestion.
        ingestion_id = result.scalar_one()

        # Prepare the original records for insertion.
        original_payload = [
            {
                "ingestion_id": ingestion_id,
                "record_stage": "original",
                "row_number": index,
                "record_data": json.dumps(record)
            }
            for index, record in enumerate(original_records, start=1)
        ]

        # Prepare the cleaned records for insertion.
        cleaned_payload = [
            {
                "ingestion_id": ingestion_id,
                "record_stage": "cleaned",
                "row_number": index,
                "record_data": json.dumps(record)
            }
            for index, record in enumerate(cleaned_records, start=1)
        ]

        # Use one reusable SQL statement for both record stages.
        insert_record_sql = text("""
            INSERT INTO staging.generic_ingestion_records (
                ingestion_id,
                record_stage,
                row_number,
                record_data
            )
            VALUES (
                :ingestion_id,
                :record_stage,
                :row_number,
                CAST(:record_data AS JSONB)
            );
        """)

        # Insert original records.
        if original_payload:
            connection.execute(
                insert_record_sql,
                original_payload
            )

        # Insert cleaned records.
        if cleaned_payload:
            connection.execute(
                insert_record_sql,
                cleaned_payload
            )

    # The transaction has committed successfully.
    # Update the in-memory execution result.
    summary["database_loaded"] = True
    summary["ingestion_id"] = ingestion_id

    # Return the database-loading result.
    return {
        "ingestion_id": ingestion_id,
        "source_name": source_name,
        "original_records_saved": len(original_payload),
        "cleaned_records_saved": len(cleaned_payload),
        "quality_reports_saved": True,
        "database_loaded": True
    }

