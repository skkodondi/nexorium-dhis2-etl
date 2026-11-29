
import re
import pandas as pd


def clean_dataframe(df, column_types=None, dhis2_value_types=None):
    """
    Clean a dataset using safe, general-purpose cleaning rules.

    The original DataFrame is never modified.
    Returns a cleaned DataFrame and a cleaning report.
    """

    # Keep an untouched copy of the original data.
    cleaned = df.copy(deep=True)

    # Store a record of every cleaning operation.
    report = []

    def log_action(action, column, count, details):
        report.append({
            "action": action,
            "column": column,
            "records_affected": int(count),
            "details": details
        })

    # Standardize column names to lowercase snake_case.
    original_columns = list(cleaned.columns)
    standardized_columns = []

    for column in original_columns:
        # Replace spaces and special characters with underscores.
        name = re.sub(r"[^a-zA-Z0-9]+", "_", str(column).strip())

        # Remove unnecessary underscores and convert to lowercase.
        name = name.strip("_").lower()

        # Provide a fallback for empty column names.
        if not name:
            name = "column"

        # Ensure column names remain unique.
        base_name = name
        counter = 2

        while name in standardized_columns:
            name = f"{base_name}_{counter}"
            counter += 1

        standardized_columns.append(name)

    cleaned.columns = standardized_columns

    changed_names = sum(
        str(old) != new
        for old, new in zip(original_columns, standardized_columns)
    )

    log_action(
        "Standardized column names",
        "All columns",
        changed_names,
        "Converted column names to unique lowercase snake_case."
    )

    # Remove rows that are completely empty.
    empty_row_mask = cleaned.isna().all(axis=1)
    empty_row_count = int(empty_row_mask.sum())

    cleaned = cleaned.loc[~empty_row_mask].copy()

    log_action(
        "Removed empty rows",
        "All columns",
        empty_row_count,
        "Removed rows containing no values."
    )

    # Convert text values to trimmed strings.
    for column in cleaned.columns:

        # Work only with text-like columns.
        if (
            pd.api.types.is_object_dtype(cleaned[column])
            or pd.api.types.is_string_dtype(cleaned[column])
        ):

            # Trim leading and trailing whitespace.
            original = cleaned[column].copy()
            trimmed = cleaned[column].astype("string").str.strip()

            whitespace_count = int(
                (original.astype("string") != trimmed).fillna(False).sum()
            )

            if whitespace_count:
                log_action(
                    "Trimmed whitespace",
                    column,
                    whitespace_count,
                    "Removed leading and trailing spaces."
                )

            # Convert blank strings into proper missing values.
            blank_mask = trimmed.eq("").fillna(False)
            blank_count = int(blank_mask.sum())

            cleaned[column] = trimmed.mask(blank_mask, pd.NA)

            if blank_count:
                log_action(
                    "Converted blanks to missing",
                    column,
                    blank_count,
                    "Blank text values were converted to missing values."
                )

    # Remove completely empty columns.
    empty_column_names = [
        column for column in cleaned.columns
        if cleaned[column].isna().all()
    ]

    if empty_column_names:
        cleaned = cleaned.drop(columns=empty_column_names)

    log_action(
        "Removed empty columns",
        "All columns",
        len(empty_column_names),
        ", ".join(empty_column_names) if empty_column_names else "None"
    )

    # Remove exact duplicate records.
    duplicate_count = int(cleaned.duplicated().sum())

    cleaned = cleaned.drop_duplicates().reset_index(drop=True)

    log_action(
        "Removed duplicate records",
        "All columns",
        duplicate_count,
        "Kept the first occurrence of each exact duplicate."
    )

    # -------------------------------------------------
    # TYPE-AWARE VALUE CONVERSION
    # -------------------------------------------------

    # DHIS2 metadata takes priority when supplied.
    if dhis2_value_types is not None:

        # Detect the DHIS2 data element identifier column.
        if "data_element" in cleaned.columns:
            element_column = "data_element"
        elif "dataelement" in cleaned.columns:
            element_column = "dataelement"
        else:
            raise ValueError(
                "DHIS2 metadata conversion requires a dataElement "
                "or data_element column."
            )

        # Confirm that the observation value column exists.
        if "value" not in cleaned.columns:
            raise ValueError(
                "DHIS2 metadata conversion requires a value column."
            )

        # Convert metadata identifiers and types into a consistent lookup.
        normalized_dhis2_types = {
            str(element_id): str(value_type).strip().upper()
            for element_id, value_type in dhis2_value_types.items()
        }

        # Retrieve the value type associated with every observation.
        row_types = cleaned[element_column].astype("string").map(
            normalized_dhis2_types
        )

        # Report data elements that have no metadata match.
        missing_metadata_count = int(row_types.isna().sum())

        if missing_metadata_count:
            log_action(
                "Missing DHIS2 value type metadata",
                "data_element",
                missing_metadata_count,
                "Some data elements have no matching value type metadata."
            )

        # Convert values according to their individual DHIS2 types.
        original_values = cleaned["value"].copy()
        # Use object dtype to support mixed DHIS2 values:
        # numeric values, dates, booleans and text.
        converted_values = original_values.astype("object").copy()

        numeric_types = {
            "NUMBER", "PERCENTAGE", "INTEGER",
            "INTEGER_POSITIVE", "INTEGER_ZERO_OR_POSITIVE",
            "INTEGER_NEGATIVE"
        }

        integer_types = {
            "INTEGER", "INTEGER_POSITIVE",
            "INTEGER_ZERO_OR_POSITIVE", "INTEGER_NEGATIVE"
        }

        for value_type in numeric_types:

            # Select only rows belonging to this numeric type.
            mask = row_types.eq(value_type).fillna(False)

            if not mask.any():
                continue

            # Convert selected observations to numeric values.
            before = original_values.loc[mask]
            converted = pd.to_numeric(before, errors="coerce")

            # Identify values that cannot be converted to numbers.
            conversion_invalid_mask = (
                before.notna() & converted.isna()
            )

            # Keep a separate mask for all numeric rule violations.
            invalid_mask = conversion_invalid_mask.copy()

            # Apply integer and range validation where necessary.
            if value_type in integer_types:

                fractional_mask = (
                    converted.notna()
                    & converted.mod(1).ne(0)
                )

                if value_type == "INTEGER_POSITIVE":
                    range_mask = converted.notna() & converted.le(0)
                elif value_type == "INTEGER_ZERO_OR_POSITIVE":
                    range_mask = converted.notna() & converted.lt(0)
                elif value_type == "INTEGER_NEGATIVE":
                    range_mask = converted.notna() & converted.ge(0)
                else:
                    range_mask = pd.Series(False, index=converted.index)

                invalid_mask = invalid_mask | fractional_mask | range_mask
                converted = converted.mask(invalid_mask)

            # Preserve original unconvertible input for the validator.
            # Other integer and range violations remain missing values.
            converted = converted.astype("object")
            converted.loc[conversion_invalid_mask] = (
                before.loc[conversion_invalid_mask]
            )

            converted_values.loc[mask] = converted

            log_action(
                "Converted DHIS2 numeric values",
                value_type,
                int(invalid_mask.sum()),
                f"Processed {value_type} values using DHIS2 metadata."
            )

        # Convert DHIS2 DATE values.
        date_mask = row_types.eq("DATE").fillna(False)

        if date_mask.any():

            before = original_values.loc[date_mask]

            converted = pd.to_datetime(
                before,
                errors="coerce",
                format="mixed"
            )

            invalid_count = int(
                (before.notna() & converted.isna()).sum()
            )

            converted_values.loc[date_mask] = converted

            log_action(
                "Converted DHIS2 date values",
                "value",
                invalid_count,
                f"Converted DATE observations. {invalid_count} invalid values became missing."
            )

        # Validate Boolean values without converting unrelated text.
        boolean_types = {"TRUE_ONLY", "BOOLEAN"}

        boolean_mask = row_types.isin(boolean_types).fillna(False)

        if boolean_mask.any():

            # Define accepted DHIS2 Boolean representations.
            allowed_boolean_values = {
                "true", "false", "1", "0"
            }

            # Select observations belonging to Boolean data elements.
            before = original_values.loc[boolean_mask]

            # Identify non-empty values outside the accepted representations.
            invalid_boolean_mask = (
                before.notna()
                & ~before.astype("string").str.strip().str.lower().isin(
                    allowed_boolean_values
                )
            )

            # Count invalid Boolean observations.
            invalid_count = int(invalid_boolean_mask.sum())

            # Replace invalid Boolean values with missing values.
            invalid_indices = before.index[invalid_boolean_mask]
            converted_values.loc[invalid_indices] = pd.NA

            # Record the validation and correction.
            log_action(
                "Validated DHIS2 Boolean values",
                "value",
                invalid_count,
                "Invalid Boolean values were converted to missing values."
            )

        # Preserve text, identifiers and other non-numeric types.
        # This includes TEXT, LONG_TEXT, MULTI_TEXT, FILE_RESOURCE,
        # ORGANISATION_UNIT, TIME and COORDINATE.
        cleaned["value"] = converted_values

    else:

        # Use explicit column types when supplied.
        if column_types is not None:

            normalized_types = {
                str(column).strip().lower(): str(data_type).strip().lower()
                for column, data_type in column_types.items()
            }

            numeric_columns = [
                column for column in cleaned.columns
                if normalized_types.get(column.lower()) in (
                    "numeric", "number", "integer", "float", "decimal"
                )
            ]

        else:

            # Preserve generic automatic detection.
            # Exclude "value" because it may contain mixed DHIS2 types.
            numeric_hints = (
                "salary", "amount", "quantity", "age", "population",
                "cases", "count", "price", "total", "number",
                "score", "income", "cost", "rate"
            )

            numeric_columns = [
                column for column in cleaned.columns
                if any(hint in column for hint in numeric_hints)
            ]

        # Convert selected generic numeric columns.
        for column in numeric_columns:

            before = cleaned[column].copy()
            converted = pd.to_numeric(before, errors="coerce")

            invalid_count = int(
                (before.notna() & converted.isna()).sum()
            )

            cleaned[column] = converted

            log_action(
                "Converted numeric column",
                column,
                invalid_count,
                f"Converted to numeric. {invalid_count} invalid values became missing."
            )

        # Identify columns likely to contain dates.
        date_hints = (
            "date", "time", "joining", "birth", "dob"
        )

        for column in cleaned.columns:

            if any(hint in column for hint in date_hints):

                before = cleaned[column].copy()

                converted = pd.to_datetime(
                    before,
                    errors="coerce",
                    format="mixed"
                )

                invalid_count = int(
                    (before.notna() & converted.isna()).sum()
                )

                cleaned[column] = converted

                log_action(
                    "Converted date column",
                    column,
                    invalid_count,
                    f"Converted to datetime. {invalid_count} invalid values became missing."
                )

    # Return the cleaned dataset and an auditable report.
    cleaning_report = pd.DataFrame(report)

    return cleaned, cleaning_report
