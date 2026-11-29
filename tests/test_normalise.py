
import pandas as pd
import pytest

from etl.normalise import (
    normalise_columns,
    validate_dhis2_records
)


def test_normalise_column_names():
    # Verify that column labels are trimmed, lowercased and standardised.
    df = pd.DataFrame({
        " Data Element ": ["DE001"],
        "Organisation Unit": ["OU001"],
        "Reporting Period": ["202501"]
    })

    result = normalise_columns(df)

    assert list(result.columns) == [
        "data_element",
        "organisation_unit",
        "reporting_period"
    ]


def test_normalise_does_not_modify_original_dataframe():
    # Verify that normalisation returns a copy rather than changing the input.
    df = pd.DataFrame({"Data Element": ["DE001"]})

    result = normalise_columns(df)

    assert "Data Element" in df.columns
    assert "data_element" in result.columns


def test_validate_accepts_valid_dhis2_records():
    # Verify that a valid DHIS2 observation passes validation.
    df = pd.DataFrame({
        "dataelement": [" DE001 "],
        "orgunit": [" OU001 "],
        "period": ["202501"],
        "value": ["125.5"]
    })

    valid, invalid = validate_dhis2_records(df)

    assert len(valid) == 1
    assert len(invalid) == 0
    assert valid.iloc[0]["dataelement"] == "DE001"
    assert valid.iloc[0]["orgunit"] == "OU001"
    assert float(valid.iloc[0]["value"]) == 125.5


def test_validate_rejects_invalid_records():
    # Test blank identifiers, malformed periods and non-numeric values.
    df = pd.DataFrame({
        "dataelement": ["", "DE002", "DE003", "DE004"],
        "orgunit": ["OU001", " ", "OU003", "OU004"],
        "period": ["202501", "202501", "20251", "202501"],
        "value": ["10", "20", "30", "not_numeric"]
    })

    valid, invalid = validate_dhis2_records(df)

    assert len(valid) == 0
    assert len(invalid) == 4


def test_validate_rejects_missing_required_columns():
    # Verify that missing canonical DHIS2 fields produce a clear error.
    df = pd.DataFrame({
        "dataelement": ["DE001"],
        "orgunit": ["OU001"],
        "period": ["202501"]
    })

    with pytest.raises(ValueError, match="Canonical DHIS2 columns missing"):
        validate_dhis2_records(df)


def test_validate_separates_valid_and_invalid_records():
    # Verify that valid and invalid observations are separated correctly.
    df = pd.DataFrame({
        "dataelement": ["DE001", "DE002"],
        "orgunit": ["OU001", "OU002"],
        "period": ["202501", "202501"],
        "value": ["100", "unknown"]
    })

    valid, invalid = validate_dhis2_records(df)

    assert len(valid) == 1
    assert len(invalid) == 1
