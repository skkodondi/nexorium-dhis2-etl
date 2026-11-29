
# Import required Python libraries.
import argparse
import json
import os
from pathlib import Path

# Import configuration and environment utilities.
import yaml
from dotenv import load_dotenv

# Import existing source connectors.
from connectors.files import read_csv, read_excel
from connectors.databases import read_query
from connectors.rest_json import read_json_records
from connectors.dhis2 import DHIS2Client

# Import database functions.
from database.connection import warehouse_engine
from database.repository import initialise, save_raw_records, log_run

# Import existing transformation and DHIS2 functions.
from etl.normalise import normalise_columns
from etl.dhis2_payload import build_data_value_set
from etl.dhis2_pipeline import run_dhis2_pipeline

# Import reusable file and REST pipelines.
from etl.file_pipeline import run_file_pipeline
from etl.rest_pipeline import run_rest_pipeline

# Define the project root directory.
ROOT = Path(__file__).resolve().parent


# Load configured data sources.
def load_config():
    with open(ROOT / "config" / "sources.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f).get("sources", {})


# Extract records using the configured connector.
def extract_source(name, cfg):
    kind = cfg["type"]

    if kind == "csv":
        return read_csv(str(ROOT / cfg["path"])).to_dict(orient="records")

    if kind == "excel":
        return read_excel(
            str(ROOT / cfg["path"]),
            cfg.get("sheet_name", 0)
        ).to_dict(orient="records")

    if kind == "database":
        url = os.getenv(cfg["url_env"], "")
        return read_query(url, cfg["query"]).to_dict(orient="records")

    if kind == "rest_json":
        return read_json_records(
            os.getenv(cfg["url_env"], ""),
            os.getenv(cfg.get("token_env", ""), ""),
            cfg.get("records_path", "results")
        )

    raise ValueError(f"Unsupported source type: {kind}")


# Initialise the warehouse database.
def cmd_init(_args):
    engine = warehouse_engine()
    try:
        initialise(engine)
        print("Initialised raw.integration_records and audit.integration_runs")
    finally:
        engine.dispose()


# Run the original generic extraction command.
def cmd_extract(args):
    sources = load_config()

    if args.source not in sources:
        raise SystemExit(f"Unknown source: {args.source}")

    cfg = sources[args.source]

    if not cfg.get("enabled", False):
        raise SystemExit(f"Source '{args.source}' is disabled")

    engine = warehouse_engine()

    try:
        records = extract_source(args.source, cfg)
        loaded = save_raw_records(engine, args.source, records)

        log_run(
            engine,
            args.source,
            "extract_to_raw",
            "success",
            len(records),
            loaded
        )

        print(f"Source: {args.source}")
        print(f"Records extracted: {len(records)}")
        print(f"Records saved to raw: {loaded}")

    except Exception as exc:
        log_run(
            engine,
            args.source,
            "extract_to_raw",
            "failed",
            details={"error": str(exc)}
        )
        raise

    finally:
        engine.dispose()


# Run the reusable CSV, Excel or REST JSON staging pipeline.
def cmd_run_source(args):
    sources = load_config()

    if args.source not in sources:
        raise SystemExit(f"Unknown source: {args.source}")

    cfg = sources[args.source]

    if not cfg.get("enabled", False):
        raise SystemExit(f"Source '{args.source}' is disabled")

    source_type = cfg["type"]

    if source_type in {"csv", "excel"}:
        file_path = ROOT / cfg["path"]
        result = run_file_pipeline(str(file_path))

    elif source_type == "rest_json":
        api_url = os.getenv(cfg["url_env"], "")

        token_env = cfg.get("token_env")
        api_token = os.getenv(token_env, "") if token_env else None

        result = run_rest_pipeline(
            url=api_url,
            token=api_token,
            records_path=cfg.get("records_path", "results")
        )

    else:
        raise SystemExit(
            f"Unsupported run-source type: {source_type}"
        )

    print("\\nMULTI-SOURCE ETL EXECUTION")
    print("==========================")

    for key, value in result.items():
        print(f"{key}: {value}")

    print("\\nPIPELINE SUCCESS:", result["status"] == "success")


# Test the DHIS2 connection.
def cmd_dhis2_test(_args):
    client = DHIS2Client(
        os.getenv("DHIS2_BASE_URL", ""),
        os.getenv("DHIS2_USERNAME", ""),
        os.getenv("DHIS2_PASSWORD", ""),
        int(os.getenv("DHIS2_TIMEOUT", "60"))
    )

    me = client.test_connection()

    print(json.dumps({
        "username": me.get("username"),
        "name": me.get("name"),
        "id": me.get("id")
    }, indent=2))


# Run the complete DHIS2 extraction pipeline.
def cmd_run_dhis2(args):
    engine = warehouse_engine()

    try:
        result = run_dhis2_pipeline(
            dataset_id=args.dataset_id,
            period=args.period,
            organisation_unit_id=args.org_unit,
            include_children=not args.no_children,
            engine=engine
        )

        print("\\nCOMPLETE DHIS2 ETL PIPELINE")
        print("===========================")

        for key, value in result.items():
            print(f"{key}: {value}")

        print("\\nPIPELINE SUCCESS:", result["status"] == "success")

    finally:
        engine.dispose()


# Build a DHIS2 payload without uploading it.
def cmd_preview(args):
    input_path = Path(args.input)

    if input_path.suffix.lower() == ".csv":
        df = read_csv(str(input_path))

    elif input_path.suffix.lower() in {".xlsx", ".xls"}:
        df = read_excel(str(input_path))

    else:
        raise SystemExit("Preview input must be CSV or Excel")

    df = normalise_columns(df)

    rename = {
        "dataelement": "dataelement",
        "orgunit": "orgunit",
        "period": "period",
        "value": "value"
    }

    df = df.rename(columns=rename)

    payload = build_data_value_set(
        df,
        args.data_set,
        args.complete_date
    )

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)

    out.write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8"
    )

    print(
        f"Dry-run payload created: {out}\\n"
        f"Data values: {len(payload['dataValues'])}\\n"
        "NOT sent to DHIS2"
    )


# Register commands and start the application.
def main():
    load_dotenv(ROOT / ".env")

    parser = argparse.ArgumentParser(
        description="Multi-source data integration and ETL application"
    )

    sub = parser.add_subparsers(required=True)

    # Register database initialisation.
    p = sub.add_parser("init-db", help="Initialise warehouse tables")
    p.set_defaults(func=cmd_init)

    # Register the original extraction command.
    p = sub.add_parser("extract", help="Extract a source into raw storage")
    p.add_argument("--source", required=True)
    p.set_defaults(func=cmd_extract)

    # Register the new reusable source pipeline command.
    p = sub.add_parser(
        "run-source",
        help="Run CSV, Excel or REST JSON staging pipeline"
    )
    p.add_argument("--source", required=True)
    p.set_defaults(func=cmd_run_source)

    # Register the DHIS2 connection test.
    p = sub.add_parser("test-dhis2", help="Test DHIS2 API connection")
    p.set_defaults(func=cmd_dhis2_test)

    # Register the DHIS2 payload preview.
    p = sub.add_parser("preview", help="Build a DHIS2 payload without uploading")
    p.add_argument("--input", required=True)
    p.add_argument("--output", default="data/outgoing/dhis2_payload.json")
    p.add_argument("--data-set")
    p.add_argument("--complete-date")
    p.set_defaults(func=cmd_preview)

    # Register the complete DHIS2 extraction pipeline.
    p = sub.add_parser("run-dhis2", help="Run complete DHIS2 ETL pipeline")
    p.add_argument("--dataset-id", required=True)
    p.add_argument("--period", required=True)
    p.add_argument("--org-unit", required=True)
    p.add_argument("--no-children", action="store_true")
    p.set_defaults(func=cmd_run_dhis2)

    # Read command-line arguments.
    args = parser.parse_args()

    # Execute the selected command.
    args.func(args)


# Run the application when executed directly.
if __name__ == "__main__":
    main()
