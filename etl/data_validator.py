
import re
import pandas as pd


def validate_dataframe(df, required_columns=None, dhis2_value_types=None):
    """
    Validate a cleaned DataFrame.

    Checks for:
    - Missing values
    - Duplicate records
    - Invalid email addresses
    - Invalid numeric values
    - Invalid dates
    - Potential numeric outliers
    - Unexpected data types

    The original DataFrame is not modified.
    """

    # Work with a copy to protect the input dataset.
    data = df.copy(deep=True)

    # Store validation findings.
    issues = []

    def add_issue(issue_type, column, count, severity, description):
        if count > 0:
            issues.append({
                "issue_type": issue_type,
                "column": column,
                "count": int(count),
                "severity": severity,
                "description": description
            })

    # 1. Check for missing values.
    # When required_columns is omitted, preserve the original behaviour.
    if required_columns is None:
        columns_to_check = list(data.columns)
    else:
        columns_to_check = list(required_columns)

        # Reject required columns that do not exist in the dataset.
        unknown_columns = [
            column for column in columns_to_check
            if column not in data.columns
        ]

        if unknown_columns:
            raise ValueError(
                f"Required columns not found: {unknown_columns}"
            )

    # Report missing values only in the selected required columns.
    for column in columns_to_check:

        missing_count = int(data[column].isna().sum())

        add_issue(
            "Missing values",
            column,
            missing_count,
            "Warning",
            "Missing values remain in a required column."
        )

    # 2. Check for duplicate records.
    duplicate_count = int(data.duplicated().sum())

    add_issue(
        "Duplicate records",
        "All columns",
        duplicate_count,
        "Warning",
        "Duplicate records remain in the dataset."
    )

    # 3. Validate email addresses.
    email_pattern = (
        r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
        r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
    )

    for column in data.columns:

        if "email" in column.lower():

            # Ignore missing values during email format validation.
            email_values = data[column].dropna().astype(str).str.strip()

            # Identify values that do not match the email pattern.
            invalid_mask = ~email_values.str.match(email_pattern)

            invalid_count = int(invalid_mask.sum())

            add_issue(
                "Invalid email format",
                column,
                invalid_count,
                "Warning",
                "Email values do not match the basic email pattern."
            )

    # 4. Check numeric columns for non-numeric values.
    numeric_hints = (
        "salary", "amount", "quantity", "age", "population",
        "cases", "count", "price", "value", "total", "number",
        "score", "income", "cost", "rate"
    )

    # Define the DHIS2 value types that should contain numeric values.
    dhis2_numeric_types = {
        "NUMBER",
        "PERCENTAGE",
        "INTEGER",
        "INTEGER_POSITIVE",
        "INTEGER_ZERO_OR_POSITIVE",
        "INTEGER_NEGATIVE"
    }

    # Prepare a metadata lookup when DHIS2 metadata is supplied.
    normalized_dhis2_types = None
    row_types = None

    if dhis2_value_types is not None:

        # Locate the normalized DHIS2 data element identifier column.
        if "data_element" in data.columns:
            element_column = "data_element"
        elif "dataelement" in data.columns:
            element_column = "dataelement"
        else:
            raise ValueError(
                "DHIS2 validation requires a dataElement "
                "or data_element column."
            )

        # Normalize metadata identifiers and value types.
        normalized_dhis2_types = {
            str(element_id): str(value_type).strip().upper()
            for element_id, value_type in dhis2_value_types.items()
        }

        # Map each observation to its DHIS2 value type.
        row_types = data[element_column].astype("string").map(
            normalized_dhis2_types
        )

    for column in data.columns:

        if any(hint in column.lower() for hint in numeric_hints):

            # Start with all records for ordinary generic validation.
            numeric_mask = pd.Series(True, index=data.index)

            # For DHIS2 observation values, validate only numeric elements.
            if (
                dhis2_value_types is not None
                and column.lower() == "value"
            ):
                numeric_mask = row_types.isin(
                    dhis2_numeric_types
                ).fillna(False)

            # Select only records that should contain numeric values.
            original = data.loc[numeric_mask, column]

            # Skip numeric checks when no numeric records are available.
            if original.empty:
                continue

            # Identify non-missing values that cannot be converted.
            converted = pd.to_numeric(original, errors="coerce")

            invalid_count = int(
                (original.notna() & converted.isna()).sum()
            )

            add_issue(
                "Invalid numeric values",
                column,
                invalid_count,
                "Warning",
                "Values cannot be interpreted as numbers."
            )

            # Check for potential outliers in valid numeric values.
            numeric_values = converted.dropna()

            if len(numeric_values) >= 4:

                q1 = numeric_values.quantile(0.25)
                q3 = numeric_values.quantile(0.75)
                iqr = q3 - q1

                lower_bound = q1 - (1.5 * iqr)
                upper_bound = q3 + (1.5 * iqr)

                outlier_count = int(
                    (
                        (numeric_values < lower_bound)
                        | (numeric_values > upper_bound)
                    ).sum()
                )

                add_issue(
                    "Potential numeric outliers",
                    column,
                    outlier_count,
                    "Review",
                    "Values fall outside the IQR statistical bounds."
                )

    # 5. Check date columns for invalid values.
    date_hints = (
        "date", "time", "joining", "birth", "dob"
    )

    for column in data.columns:

        if any(hint in column.lower() for hint in date_hints):

            # Check values without modifying the original column.
            original = data[column]

            converted = pd.to_datetime(
                original,
                errors="coerce",
                format="mixed"
            )

            invalid_count = int(
                (original.notna() & converted.isna()).sum()
            )

            add_issue(
                "Invalid date values",
                column,
                invalid_count,
                "Warning",
                "Values cannot be interpreted as valid dates."
            )

    # 6. Build the validation report.
    validation_report = pd.DataFrame(
        issues,
        columns=[
            "issue_type",
            "column",
            "count",
            "severity",
            "description"
        ]
    )

    # 7. Summarize the validation results.
    summary = {
        "total_rows": len(data),
        "total_columns": len(data.columns),
        "total_issues": len(validation_report),
        "total_records_with_duplicates": duplicate_count,
        "validation_passed": validation_report.empty
    }

    # Return findings without changing the supplied DataFrame.
    return {
        "summary": summary,
        "issues": validation_report
    }
