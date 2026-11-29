from .normalise import validate_dhis2_records


def build_data_value_set(df, data_set: str | None = None, complete_date: str | None = None):
    valid, invalid = validate_dhis2_records(df)
    if invalid.empty is False:
        raise ValueError(f"Refusing to build import payload: {len(invalid)} invalid records found")
    payload = {"dataValues": []}
    if data_set:
        payload["dataSet"] = data_set
    if complete_date:
        payload["completeDate"] = complete_date
    optional = ["categoryoptioncombo", "attributeoptioncombo", "comment", "storedby"]
    for _, row in valid.iterrows():
        item = {
            "dataElement": row["dataelement"],
            "orgUnit": row["orgunit"],
            "period": row["period"],
            "value": row["value"],
        }
        for col in optional:
            if col in valid.columns and str(row[col]).strip():
                api_key = {"categoryoptioncombo": "categoryOptionCombo", "attributeoptioncombo": "attributeOptionCombo", "storedby": "storedBy"}.get(col, col)
                item[api_key] = str(row[col]).strip()
        payload["dataValues"].append(item)
    return payload
