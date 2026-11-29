
import pandas as pd
import pytest

from types import SimpleNamespace
from database.repository import load_dhis2_records_safely


# Simulate the database connection and transaction.
# No real PostgreSQL connection is opened by these tests.

class FakeResult:
    def __init__(self, rows=None, rowcount=0):
        self.rows = rows or []
        self.rowcount = rowcount

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, existing_records=None, conflict_on_insert=False):
        self.existing_records = existing_records or []
        self.inserted_records = []
        self.conflict_on_insert = conflict_on_insert

    def execute(self, statement, parameters=None):
        sql = str(statement)

        # Simulate the SELECT query that retrieves existing observations.
        if "SELECT record_json" in sql:
            return FakeResult([
                SimpleNamespace(record_json=record)
                for record in self.existing_records
            ])

        # Capture records passed to the INSERT statement.
        if "INSERT INTO raw.integration_records" in sql:
            if isinstance(parameters, list):
                self.inserted_records.extend(parameters)
            else:
                self.inserted_records.append(parameters)

            # Simulate a concurrent process winning the insert race.
            if self.conflict_on_insert:
                return FakeResult(rowcount=0)

            return FakeResult(rowcount=1)

        raise AssertionError(f"Unexpected SQL statement: {sql}")


class FakeTransaction:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self.connection

    def __exit__(self, exc_type, exc_value, traceback):
        # Simulate transaction completion without a real database.
        return False


class FakeEngine:
    def __init__(self, existing_records=None):
        self.connection = FakeConnection(existing_records)

    def begin(self):
        return FakeTransaction(self.connection)


# Standardised DHIS2 observation used by the tests.
def sample_record():
    return {
        "dataset_id": "OsPTWNqq26W",
        "period": "202501",
        "organisation_unit_id": "OU001",
        "data_element_id": "DE001",
        "category_option_combo_id": "COC001",
        "value": "25"
    }


def test_loader_inserts_new_observation():
    # A new observation should be inserted when no matching key exists.
    engine = FakeEngine()
    df = pd.DataFrame([sample_record()])

    result = load_dhis2_records_safely(engine, df)

    assert result["incoming"] == 1
    assert result["inserted"] == 1
    assert result["skipped"] == 0
    assert len(engine.connection.inserted_records) == 1


def test_loader_skips_existing_observation():
    # An observation already stored should not be inserted again.
    existing = sample_record()
    engine = FakeEngine(existing_records=[existing])
    df = pd.DataFrame([sample_record()])

    result = load_dhis2_records_safely(engine, df)

    assert result["incoming"] == 1
    assert result["inserted"] == 0
    assert result["skipped"] == 1
    assert len(engine.connection.inserted_records) == 0


def test_loader_rejects_duplicate_incoming_keys():
    # Two observations with the same business key must be rejected.
    engine = FakeEngine()
    record = sample_record()
    df = pd.DataFrame([record, record])

    with pytest.raises(ValueError, match="duplicate business keys"):
        load_dhis2_records_safely(engine, df)


def test_loader_rejects_missing_business_key_column():
    # The loader must reject a DataFrame without all five key columns.
    engine = FakeEngine()
    df = pd.DataFrame([{
        "dataset_id": "OsPTWNqq26W",
        "period": "202501",
        "organisation_unit_id": "OU001",
        "data_element_id": "DE001",
        "value": "25"
    }])

    with pytest.raises(ValueError, match="Missing required business key"):
        load_dhis2_records_safely(engine, df)


def test_loader_rejects_multiple_reporting_periods():
    # A single load operation must contain one dataset and one period.
    engine = FakeEngine()
    first = sample_record()
    second = sample_record()
    second["period"] = "202502"

    df = pd.DataFrame([first, second])

    with pytest.raises(ValueError, match="one dataset and one reporting period"):
        load_dhis2_records_safely(engine, df)


def test_loader_handles_empty_dataframe():
    # An empty extraction should return zero counts without accessing a database.
    engine = FakeEngine()

    df = pd.DataFrame(columns=[
        "dataset_id",
        "period",
        "organisation_unit_id",
        "data_element_id",
        "category_option_combo_id"
    ])

    result = load_dhis2_records_safely(engine, df)

    assert result["incoming"] == 0
    assert result["inserted"] == 0
    assert result["skipped"] == 0
    assert len(engine.connection.inserted_records) == 0


def test_loader_skips_record_inserted_by_concurrent_process():
    # Simulate another ETL process inserting the same record after our SELECT.
    engine = FakeEngine()
    engine.connection.conflict_on_insert = True

    df = pd.DataFrame([sample_record()])

    result = load_dhis2_records_safely(engine, df)

    assert result["incoming"] == 1
    assert result["inserted"] == 0
    assert result["skipped"] == 1
