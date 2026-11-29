
# Import pandas for dataset inspection.
import pandas as pd

# Import regular expressions for column-name checks.
import re


def profile_dataframe(df, dhis2_value_types=None):
    """
    Inspect any DataFrame and return a general data-quality report.

    This function does not modify the original DataFrame.
    """

    # Work on a copy so profiling never changes the source data.
    data = df.copy()

    # Store detected issues in a list.
    issues = []

    # DHIS2 value types that should contain numeric observations.
    numeric_dhis2_types = {
        "NUMBER",
        "PERCENTAGE",
        "INTEGER",
        "INTEGER_POSITIVE",
        "INTEGER_ZERO_OR_POSITIVE",
        "INTEGER_NEGATIVE"
    }

    # Prepare a lookup for data elements when DHIS2 metadata is supplied.
    dhis2_numeric_elements = None

    if dhis2_value_types is not None:
        dhis2_numeric_elements = {
            str(element_id): str(value_type).upper()
            for element_id, value_type in dhis2_value_types.items()
        }


    # --------------------------------------------------------
    # 1. BASIC DATASET INFORMATION
    # --------------------------------------------------------

    total_rows = len(data)
    total_columns = len(data.columns)

    # --------------------------------------------------------
    # 2. EMPTY ROWS AND EMPTY COLUMNS
    # --------------------------------------------------------

    # Identify rows where every value is missing or blank.
    empty_rows = (
        data.isna().all(axis=1)
        | data.astype("string").apply(
            lambda col: col.str.strip().eq("").fillna(False)
        ).all(axis=1)
    )

    empty_row_count = int(empty_rows.sum())

    # Identify columns containing only missing or blank values.
    empty_columns = []

    for column in data.columns:
        values = data[column]

        # Count non-empty values in the column.
        non_empty = values.notna()

        if values.dtype == "object" or pd.api.types.is_string_dtype(values):
            non_empty = non_empty & (
                values.astype("string").str.strip() != ""
            )

        if not non_empty.any():
            empty_columns.append(str(column))

    # --------------------------------------------------------
    # 3. EXACT DUPLICATE RECORDS
    # --------------------------------------------------------

    duplicate_mask = data.duplicated(keep="first")
    duplicate_count = int(duplicate_mask.sum())

    if duplicate_count:
        issues.append({
            "issue_type": "Duplicate records",
            "column": "All columns",
            "count": duplicate_count,
            "severity": "Warning",
            "description": "Exact duplicate rows detected."
        })

    # --------------------------------------------------------
    # 4. COLUMN-BY-COLUMN QUALITY CHECKS
    # --------------------------------------------------------

    column_report = []

    for column in data.columns:

        values = data[column]

        # Count missing values.
        missing_count = int(values.isna().sum())

        # Count blank text values.
        blank_count = 0

        if values.dtype == "object" or pd.api.types.is_string_dtype(values):
            blank_count = int(
                values.astype("string").str.strip().eq("").fillna(False).sum()
            )

        # Count values with leading or trailing spaces.
        whitespace_count = 0

        if values.dtype == "object" or pd.api.types.is_string_dtype(values):
            text_values = values.dropna().astype(str)

            whitespace_count = int(
                (text_values != text_values.str.strip()).sum()
            )

        # Check whether the column contains mixed data types.
        type_counts = values.dropna().map(
            lambda value: type(value).__name__
        ).value_counts()

        mixed_types = len(type_counts) > 1

        # Detect possible numeric outliers using the IQR method.
        outlier_count = 0

        # Start with all values for ordinary datasets.
        numeric_candidates = values.copy()

        # For DHIS2 value columns, retain only numeric data elements.
        if (
            dhis2_numeric_elements is not None
            and str(column).strip().lower() == "value"
        ):
            # Find the data-element identifier column.
            element_column = next(
                (
                    name for name in data.columns
                    if str(name).strip().lower() in {
                        "data_element", "dataelement"
                    }
                ),
                None
            )

            if element_column is not None:
                # Select rows whose DHIS2 metadata declares a numeric type.
                numeric_mask = data[element_column].astype(str).map(
                    dhis2_numeric_elements
                ).isin(numeric_dhis2_types)

                numeric_candidates = values.loc[numeric_mask]
            else:
                # Do not guess numeric types when element identifiers are absent.
                numeric_candidates = values.iloc[0:0]

        # Convert eligible values to numbers for statistical analysis.
        numeric_values = pd.to_numeric(
            numeric_candidates, errors="coerce"
        ).dropna()

        if len(numeric_values) >= 4:
            q1 = numeric_values.quantile(0.25)
            q3 = numeric_values.quantile(0.75)
            iqr = q3 - q1

            # Only calculate bounds when the IQR is meaningful.
            if iqr > 0:
                lower_bound = q1 - (1.5 * iqr)
                upper_bound = q3 + (1.5 * iqr)

                outlier_count = int(
                    (
                        (numeric_values < lower_bound)
                        | (numeric_values > upper_bound)
                    ).sum()
                )

        # Record column-level statistics.
        column_report.append({
            "column": str(column),
            "data_type": str(values.dtype),
            "missing_values": missing_count,
            "blank_values": blank_count,
            "whitespace_issues": whitespace_count,
            "mixed_types": mixed_types,
            "possible_outliers": outlier_count,
            "unique_values": int(values.nunique(dropna=True))
        })

        # Add detected issues to the main report.
        if missing_count or blank_count:
            issues.append({
                "issue_type": "Missing or blank values",
                "column": str(column),
                "count": missing_count + blank_count,
                "severity": "Warning",
                "description": "Missing or empty values detected."
            })

        if whitespace_count:
            issues.append({
                "issue_type": "Unnecessary whitespace",
                "column": str(column),
                "count": whitespace_count,
                "severity": "Low",
                "description": "Leading or trailing spaces detected."
            })

        if mixed_types:
            issues.append({
                "issue_type": "Mixed data types",
                "column": str(column),
                "count": len(type_counts),
                "severity": "Warning",
                "description": "More than one underlying Python data type detected."
            })

        if outlier_count:
            issues.append({
                "issue_type": "Possible numeric outliers",
                "column": str(column),
                "count": outlier_count,
                "severity": "Review",
                "description": "Values outside the IQR statistical bounds."
            })

    # --------------------------------------------------------
    # 5. COLUMN-NAME QUALITY
    # --------------------------------------------------------

    column_name_issues = []

    for column in data.columns:
        name = str(column)

        # Identify spaces, punctuation and unusual characters.
        if (
            name != name.strip()
            or not re.fullmatch(r"[A-Za-z0-9_]+", name)
        ):
            column_name_issues.append(name)

    if column_name_issues:
        issues.append({
            "issue_type": "Non-standard column names",
            "column": ", ".join(column_name_issues),
            "count": len(column_name_issues),
            "severity": "Low",
            "description": "Column names contain spaces or special characters."
        })

    # --------------------------------------------------------

    # --------------------------------------------------------
    # FORMAT DETECTION: NUMERIC, DATE AND EMAIL
    # --------------------------------------------------------

    # Store detected invalid formats separately.
    format_report = []

    # Column-name hints help identify the expected data format.
    numeric_hints = [
        "salary", "amount", "quantity", "age", "population",
        "cases", "count", "price", "value", "total", "number",
        "score", "income", "cost", "rate"
    ]

    date_hints = [
        "date", "time", "joining", "birth", "dob"
    ]

    for column in data.columns:

        # Ignore empty values during format validation.
        values = data[column].dropna().astype(str).str.strip()
        values = values[values != ""]

        if len(values) == 0:
            continue

        column_name = str(column).lower().strip()

        # Detect columns that appear to contain numeric values.
        if any(hint in column_name for hint in numeric_hints):

            # Start with the non-empty values in this column.
            numeric_check_values = values.copy()

            # For DHIS2 value columns, check only numeric data elements.
            if (
                dhis2_numeric_elements is not None
                and column_name == "value"
            ):
                # Find the data-element identifier column.
                element_column = next(
                    (
                        name for name in data.columns
                        if str(name).strip().lower() in {
                            "data_element", "dataelement"
                        }
                    ),
                    None
                )

                if element_column is not None:
                    # Identify observations with numeric DHIS2 value types.
                    numeric_mask = data[element_column].astype(str).map(
                        dhis2_numeric_elements
                    ).isin(numeric_dhis2_types)

                    # Keep only non-empty numeric observations.
                    numeric_check_values = values.loc[
                        numeric_mask.loc[values.index]
                    ]
                else:
                    # Avoid treating unknown DHIS2 value types as numeric.
                    numeric_check_values = values.iloc[0:0]

            # Convert only the eligible observations to numbers.
            numeric_values = pd.to_numeric(
                numeric_check_values.str.replace(",", "", regex=False),
                errors="coerce"
            )

            invalid_count = int(numeric_values.isna().sum())

            if invalid_count:
                format_report.append({
                    "column": str(column),
                    "expected_format": "Numeric",
                    "invalid_values": invalid_count
                })

                issues.append({
                    "issue_type": "Invalid numeric format",
                    "column": str(column),
                    "count": invalid_count,
                    "severity": "Warning",
                    "description": "Values could not be converted to numbers."
                })

        # Detect columns that appear to contain dates.
        if any(hint in column_name for hint in date_hints):

            parsed_dates = pd.to_datetime(
                values,
                errors="coerce",
                format="mixed"
            )

            invalid_count = int(parsed_dates.isna().sum())

            if invalid_count:
                format_report.append({
                    "column": str(column),
                    "expected_format": "Date",
                    "invalid_values": invalid_count
                })

                issues.append({
                    "issue_type": "Invalid date format",
                    "column": str(column),
                    "count": invalid_count,
                    "severity": "Warning",
                    "description": "Some values could not be recognised as dates."
                })

        # Detect email columns by name or recognisable email values.
        is_email_column = (
            "email" in column_name
            or "e-mail" in column_name
        )

        if is_email_column:

            email_pattern = (
                r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
                r"@[A-Za-z0-9-]+(?:\\.[A-Za-z0-9-]+)+$"
            )

            valid_emails = values.str.fullmatch(
                email_pattern
            ).fillna(False)

            invalid_count = int((~valid_emails).sum())

            if invalid_count:
                format_report.append({
                    "column": str(column),
                    "expected_format": "Email",
                    "invalid_values": invalid_count
                })

                issues.append({
                    "issue_type": "Invalid email format",
                    "column": str(column),
                    "count": invalid_count,
                    "severity": "Warning",
                    "description": "Some values do not match a basic email pattern."
                })

        # 6. BUILD THE REPORT
    # --------------------------------------------------------

    summary = {
        "total_rows": total_rows,
        "total_columns": total_columns,
        "duplicate_rows": duplicate_count,
        "empty_rows": empty_row_count,
        "empty_columns": len(empty_columns),
        "total_missing_values": int(data.isna().sum().sum()),
        "columns_with_quality_issues": sum(
            1 for item in column_report
            if (
                item["missing_values"]
                or item["blank_values"]
                or item["whitespace_issues"]
                or item["mixed_types"]
                or item["possible_outliers"]
            )
        )
    }

    # Convert the reports into DataFrames for display.
    column_report_df = pd.DataFrame(column_report)

    issues_df = pd.DataFrame(
        issues,
        columns=[
            "issue_type",
            "column",
            "count",
            "severity",
            "description"
        ]
    )

    # Return the complete profiling results.
    return {
        "summary": summary,
        "column_report": column_report_df,
        "issues": issues_df,
        "format_report": pd.DataFrame(format_report),
        "empty_columns": empty_columns,
        "empty_row_mask": empty_rows
    }
