import requests


def read_json_records(url: str, token: str | None = None, records_path: str = "results", timeout: int = 60):
    if not url:
        raise ValueError("REST export URL is not configured")
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Token {token}"
    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    value = payload
    for part in records_path.split(".") if records_path else []:
        value = value[part]
    if not isinstance(value, list):
        raise ValueError(f"Expected a list of records at JSON path '{records_path}'")
    return value
