
# Import timezone-aware date and time utilities.
from datetime import datetime, timezone

# Import SQLAlchemy SQL execution helper.
from sqlalchemy import text

# Import the existing REST API connector.
from connectors.rest_json import read_json_records

# Import the PostgreSQL warehouse connection.
from database.connection import warehouse_engine

# Import the existing audit logging function.
from database.repository import log_run


def run_rest_pipeline(url, records_path="", token=None):
    """Extract, validate and load REST JSON posts into PostgreSQL."""

    # Record when the pipeline starts.
    run_started = datetime.now(timezone.utc)

    # Initialise execution counters.
    records_read = 0
    records_loaded = 0
    records_invalid = 0

    # Create the warehouse engine.
    engine = warehouse_engine()

    try:
        # STEP 1: Extract records from the REST API.
        records = read_json_records(
            url=url,
            token=token,
            records_path=records_path
        )

        # Count the extracted records.
        records_read = len(records)

        # STEP 2: Validate and standardise the extracted records.
        valid_records = []
        seen_post_ids = set()

        for record in records:

            # Ensure each extracted item is a dictionary.
            if not isinstance(record, dict):
                records_invalid += 1
                continue

            try:
                # Convert source identifiers into integers.
                user_id = int(record["userId"])
                post_id = int(record["id"])

                # Extract and clean the text fields.
                title = str(record["title"]).strip()
                body = str(record["body"]).strip()

                # Reject invalid identifiers or empty text.
                if user_id <= 0 or post_id <= 0 or not title or not body:
                    records_invalid += 1
                    continue

                # Reject repeated post IDs within this API response.
                if post_id in seen_post_ids:
                    records_invalid += 1
                    continue

                # Track the post ID to prevent payload duplicates.
                seen_post_ids.add(post_id)

                # Store the validated record using database column names.
                valid_records.append({
                    "user_id": user_id,
                    "post_id": post_id,
                    "title": title,
                    "body": body
                })

            except (KeyError, TypeError, ValueError):
                # Count records with missing or invalid fields.
                records_invalid += 1

        # STEP 3: Create the dedicated staging table if necessary.
        create_table_sql = text("""
            CREATE TABLE IF NOT EXISTS staging.demo_rest_api_posts (
                user_id INTEGER NOT NULL,
                post_id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
            )
        """)

        with engine.begin() as connection:
            connection.execute(create_table_sql)

        # STEP 4: Load validated records without inserting duplicates.
        insert_sql = text("""
            INSERT INTO staging.demo_rest_api_posts (
                user_id,
                post_id,
                title,
                body
            )
            VALUES (
                :user_id,
                :post_id,
                :title,
                :body
            )
            ON CONFLICT (post_id) DO NOTHING
        """)

        if valid_records:
            with engine.begin() as connection:
                result = connection.execute(insert_sql, valid_records)

                # Capture the number of inserted records.
                records_loaded = max(result.rowcount, 0)

        # STEP 5: Calculate records skipped during loading.
        records_skipped = len(valid_records) - records_loaded

        # STEP 6: Record successful execution in the audit table.
        log_run(
            engine,
            "rest_api_json",
            "rest_json_to_staging",
            "success",
            records_read=records_read,
            records_loaded=records_loaded,
            details={
                "staging_table": "staging.demo_rest_api_posts",
                "records_invalid": records_invalid,
                "records_skipped": records_skipped,
                "duplicate_protection": "ON CONFLICT DO NOTHING"
            },
            started_at=run_started,
            finished_at=datetime.now(timezone.utc)
        )

        # Return a summary of the completed pipeline.
        return {
            "status": "success",
            "records_read": records_read,
            "records_loaded": records_loaded,
            "records_invalid": records_invalid,
            "records_skipped": records_skipped,
            "audit_logged": True
        }

    except Exception as exc:

        # Record failed execution in the audit table.
        log_run(
            engine,
            "rest_api_json",
            "rest_json_to_staging",
            "failed",
            records_read=records_read,
            records_loaded=records_loaded,
            details={"error": str(exc)},
            started_at=run_started,
            finished_at=datetime.now(timezone.utc)
        )

        # Re-raise the error so the calling application sees the failure.
        raise

    finally:
        # Release the database engine resources.
        engine.dispose()
