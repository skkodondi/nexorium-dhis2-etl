import pandas as pd


def normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise column labels only; source-specific business mappings remain explicit."""
    result = df.copy()
    result.columns = [str(c).strip().lower().replace(" ", "_") for c in result.columns]
    result = result.replace({pd.NA: None})
    return result


def validate_dhis2_records(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    required = ["dataelement", "orgunit", "period", "value"]
    missing_columns = [c for c in required if c not in df.columns]
    if missing_columns:
        raise ValueError("Canonical DHIS2 columns missing: " + ", ".join(missing_columns))
    work = df.copy()
    for col in required:
        work[col] = work[col].astype(str).str.strip()
    numeric = pd.to_numeric(work["value"], errors="coerce")
    valid_mask = (
        work["dataelement"].ne("") & work["orgunit"].ne("") &
        work["period"].str.match(r"^\d{6}$") & numeric.notna()
    )
    valid = work.loc[valid_mask].copy()
    invalid = work.loc[~valid_mask].copy()
    valid["value"] = numeric.loc[valid_mask].map(lambda x: format(x, "f")).values
    return valid, invalid
