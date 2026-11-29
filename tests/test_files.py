
# Import Pandas for creating test datasets.
import pandas as pd

# Import pytest for assertions and temporary test files.
import pytest

# Import the CSV and Excel connector functions.
from connectors.files import read_csv, read_excel


def test_read_csv_success(tmp_path):
    # Create a CSV file containing ordinary and empty values.
    file_path = tmp_path / "sample.csv"
    file_path.write_text(
        "data_element,period,value\n"
        "DE001,202501,100\n"
        "DE002,202502,\n",
        encoding="utf-8"
    )

    # Read the CSV file using the project connector.
    result = read_csv(str(file_path))

    # Verify the extracted records and column names.
    assert len(result) == 2
    assert list(result.columns) == ["data_element", "period", "value"]
    assert result.iloc[0]["value"] == "100"
    assert result.iloc[1]["value"] == ""


def test_read_csv_preserves_text_values(tmp_path):
    # Create a CSV containing values that Pandas might otherwise interpret as missing.
    file_path = tmp_path / "text_values.csv"
    file_path.write_text(
        "code,status\n"
        "001,NA\n"
        "002,NULL\n",
        encoding="utf-8"
    )

    # Read all values as strings without converting NA or NULL.
    result = read_csv(str(file_path))

    # Confirm that identifiers and text values are preserved.
    assert result.iloc[0]["code"] == "001"
    assert result.iloc[0]["status"] == "NA"
    assert result.iloc[1]["status"] == "NULL"


def test_read_excel_success(tmp_path):
    # Create a small Excel workbook for testing.
    file_path = tmp_path / "sample.xlsx"

    # Prepare a DataFrame containing an empty cell.
    df = pd.DataFrame({
        "data_element": ["DE001", "DE002"],
        "period": ["202501", "202502"],
        "value": ["100", None]
    })

    # Write the test data to an Excel worksheet.
    df.to_excel(file_path, index=False, sheet_name="Data")

    # Read the selected worksheet.
    result = read_excel(str(file_path), sheet_name="Data")

    # Verify the extracted records and missing-cell handling.
    assert len(result) == 2
    assert result.iloc[0]["value"] == "100"
    assert result.iloc[1]["value"] == ""


def test_read_excel_selects_requested_sheet(tmp_path):
    # Create a workbook containing two worksheets.
    file_path = tmp_path / "multiple_sheets.xlsx"

    with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
        # Write different data to each worksheet.
        pd.DataFrame({"value": ["first"]}).to_excel(
            writer, sheet_name="First", index=False
        )
        pd.DataFrame({"value": ["second"]}).to_excel(
            writer, sheet_name="Second", index=False
        )

    # Read the second worksheet by name.
    result = read_excel(str(file_path), sheet_name="Second")

    # Confirm that the requested worksheet was selected.
    assert result.iloc[0]["value"] == "second"


def test_read_csv_rejects_missing_file(tmp_path):
    # Define a CSV path that does not exist.
    file_path = tmp_path / "missing.csv"

    # Verify that a clear file-not-found error is raised.
    with pytest.raises(FileNotFoundError):
        read_csv(str(file_path))


def test_read_excel_rejects_missing_file(tmp_path):
    # Define an Excel path that does not exist.
    file_path = tmp_path / "missing.xlsx"

    # Verify that a clear file-not-found error is raised.
    with pytest.raises(FileNotFoundError):
        read_excel(str(file_path))


def test_read_csv_rejects_unsupported_extension(tmp_path):
    # Create a file with an unsupported extension.
    file_path = tmp_path / "sample.txt"
    file_path.write_text("value\n100\n", encoding="utf-8")

    # Verify that the connector rejects the file type.
    with pytest.raises(ValueError, match="Unsupported file extension"):
        read_csv(str(file_path))


def test_read_csv_rejects_empty_file(tmp_path):
    # Create an empty CSV file.
    file_path = tmp_path / "empty.csv"
    file_path.write_text("", encoding="utf-8")

    # Verify that an empty file produces a clear error.
    with pytest.raises(ValueError, match="no readable data"):
        read_csv(str(file_path))


def test_read_csv_rejects_duplicate_headers(tmp_path):
    # Create a CSV containing duplicate column names.
    file_path = tmp_path / "duplicate.csv"
    file_path.write_text(
        "value,value\n"
        "100,200\n",
        encoding="utf-8"
    )

    # Verify that duplicate column names are rejected.
    with pytest.raises(ValueError, match="duplicate column names"):
        read_csv(str(file_path))


def test_read_excel_rejects_invalid_sheet(tmp_path):
    # Create a workbook with one worksheet.
    file_path = tmp_path / "sample.xlsx"
    pd.DataFrame({"value": ["100"]}).to_excel(
        file_path, index=False, sheet_name="Data"
    )

    # Verify that a missing worksheet is reported clearly.
    with pytest.raises(ValueError, match="Unable to read worksheet"):
        read_excel(str(file_path), sheet_name="Missing")


def test_read_excel_rejects_duplicate_headers(tmp_path):
    # Create an Excel workbook with duplicate column headings.
    file_path = tmp_path / "duplicate.xlsx"

    # Write the duplicate headers directly into the worksheet.
    from openpyxl import Workbook
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["value", "value"])
    worksheet.append(["100", "200"])
    workbook.save(file_path)

    # Verify that duplicate headers are rejected.
    with pytest.raises(ValueError, match="duplicate column names"):
        read_excel(str(file_path))
