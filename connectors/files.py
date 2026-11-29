
# Import CSV utilities for inspecting original CSV headers.
import csv

# Import Path for safe file-system handling.
from pathlib import Path

# Import Pandas for tabular data extraction.
import pandas as pd

# Import OpenPyXL for inspecting original XLSX headers.
from openpyxl import load_workbook


def _validate_file(path: str, allowed_extensions: set[str]) -> Path:
    """Validate that an input file exists and has an allowed extension."""

    # Expand user directory references.
    file_path = Path(path).expanduser()

    # Reject missing files.
    if not file_path.is_file():
        raise FileNotFoundError(f"Input file does not exist: {file_path}")

    # Reject unsupported file extensions.
    if file_path.suffix.lower() not in allowed_extensions:
        raise ValueError(
            f"Unsupported file extension: {file_path.suffix}. "
            f"Expected one of: {sorted(allowed_extensions)}"
        )

    return file_path


def _check_duplicate_headers(headers, source: str):
    """Inspect original headers before Pandas can rename duplicates."""

    # Convert header values to trimmed strings.
    cleaned = [
        "" if header is None else str(header).strip()
        for header in headers
    ]

    # Reject blank column names.
    if any(not header for header in cleaned):
        raise ValueError(f"{source} contains blank column names.")

    # Find repeated original column names.
    seen = set()
    duplicates = set()

    for header in cleaned:
        if header in seen:
            duplicates.add(header)
        seen.add(header)

    # Reject duplicate headers.
    if duplicates:
        raise ValueError(
            f"{source} contains duplicate column names: "
            f"{sorted(duplicates)}"
        )


def _validate_dataframe(df: pd.DataFrame, source: str) -> pd.DataFrame:
    """Validate the structure of an extracted DataFrame."""

    # Reject files without data rows.
    if df.empty:
        raise ValueError(f"{source} contains no data rows.")

    # Trim whitespace from column labels.
    df.columns = [str(column).strip() for column in df.columns]

    # Reject blank headers.
    if any(not column for column in df.columns):
        raise ValueError(f"{source} contains blank column names.")

    # Perform a final duplicate check.
    if df.columns.duplicated().any():
        duplicates = df.columns[df.columns.duplicated()].tolist()
        raise ValueError(
            f"{source} contains duplicate column names: {duplicates}"
        )

    return df


def read_csv(
    path: str,
    encoding: str = "utf-8-sig",
    sep: str = ","
) -> pd.DataFrame:
    """Read CSV data while preserving source values as strings."""

    # Validate the file path and extension.
    file_path = _validate_file(path, {".csv"})

    try:
        # Inspect original CSV headers before Pandas reads the file.
        with open(file_path, "r", encoding=encoding, newline="") as csv_file:
            reader = csv.reader(csv_file, delimiter=sep)
            original_headers = next(reader, [])

        # Reject empty files and invalid or duplicate headers.
        if not original_headers:
            raise ValueError(
                f"CSV file contains no readable data: {file_path}"
            )

        _check_duplicate_headers(original_headers, str(file_path))

        # Read values as strings and preserve empty cells.
        df = pd.read_csv(
            file_path,
            dtype=str,
            keep_default_na=False,
            encoding=encoding,
            sep=sep
        )

        # Validate the extracted records.
        return _validate_dataframe(df, str(file_path))

    except pd.errors.EmptyDataError as exc:
        raise ValueError(
            f"CSV file contains no readable data: {file_path}"
        ) from exc

    except UnicodeDecodeError as exc:
        raise ValueError(
            f"Unable to decode CSV file {file_path} using {encoding}."
        ) from exc

    except pd.errors.ParserError as exc:
        raise ValueError(
            f"Unable to parse CSV file: {file_path}"
        ) from exc


def read_excel(path: str, sheet_name=0) -> pd.DataFrame:
    """Read an Excel worksheet while preserving values as strings."""

    # Validate the Excel file path and extension.
    file_path = _validate_file(path, {".xlsx", ".xls"})

    try:
        # Inspect the original headers before Pandas reads the worksheet.
        if file_path.suffix.lower() == ".xlsx":

            # Open the workbook for read-only header inspection.
            workbook = load_workbook(
                file_path,
                read_only=True,
                data_only=True
            )

            try:
                # Resolve the requested worksheet by name or index.
                if isinstance(sheet_name, int):
                    if sheet_name < 0 or sheet_name >= len(workbook.sheetnames):
                        raise ValueError(
                            f"Worksheet index {sheet_name} does not exist."
                        )
                    selected_sheet = workbook.sheetnames[sheet_name]
                else:
                    if sheet_name not in workbook.sheetnames:
                        raise ValueError(
                            f"Worksheet {sheet_name!r} does not exist."
                        )
                    selected_sheet = sheet_name

                # Read the original first row of the worksheet.
                worksheet = workbook[selected_sheet]
                original_headers = next(
                    worksheet.iter_rows(
                        min_row=1,
                        max_row=1,
                        values_only=True
                    ),
                    ()
                )

                # Check original worksheet headers for duplicates.
                _check_duplicate_headers(
                    original_headers,
                    f"{file_path} [{selected_sheet}]"
                )

            finally:
                # Close the workbook after inspection.
                workbook.close()

        else:
            # Inspect legacy XLS headers using the optional xlrd package.
            try:
                import xlrd
            except ImportError as exc:
                raise ValueError(
                    "Reading .xls files requires xlrd. "
                    "Install xlrd in the project environment."
                ) from exc

            # Open the legacy workbook.
            workbook = xlrd.open_workbook(str(file_path))

            # Resolve the requested worksheet.
            if isinstance(sheet_name, int):
                if sheet_name < 0 or sheet_name >= workbook.nsheets:
                    raise ValueError(
                        f"Worksheet index {sheet_name} does not exist."
                    )
                worksheet = workbook.sheet_by_index(sheet_name)
            else:
                worksheet = workbook.sheet_by_name(sheet_name)

            # Inspect original XLS column names.
            original_headers = (
                worksheet.row_values(0) if worksheet.nrows else []
            )

            # Check the original headers.
            _check_duplicate_headers(
                original_headers,
                f"{file_path} [{worksheet.name}]"
            )

        # Extract the requested worksheet.
        df = pd.read_excel(
            file_path,
            sheet_name=sheet_name,
            dtype=str
        )

        # Convert missing Excel cells to empty strings.
        df = df.fillna("")

        # Validate the resulting DataFrame.
        return _validate_dataframe(df, str(file_path))

    except ValueError as exc:
        # Preserve duplicate-header and blank-header errors.
        if "duplicate column names" in str(exc) or "blank column names" in str(exc):
            raise

        # Report worksheet selection and validation errors clearly.
        raise ValueError(
            f"Unable to read worksheet {sheet_name!r} "
            f"from {file_path}: {exc}"
        ) from exc

    except Exception as exc:
        # Report unexpected Excel extraction failures.
        raise ValueError(
            f"Unable to read Excel file {file_path}: {exc}"
        ) from exc
