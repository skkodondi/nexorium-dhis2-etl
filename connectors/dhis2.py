
# Import requests for communicating with the DHIS2 REST API
import requests

# Import Pandas for organising extracted data into DataFrames
import pandas as pd

# Import datetime utilities for recording extraction timestamps
from datetime import datetime, timezone


class DHIS2Client:

    # Initialise the DHIS2 client with connection credentials
    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        timeout: int = 60
    ):

        # Ensure all required connection settings are provided
        if not base_url or not username or not password:
            raise ValueError(
                "DHIS2 URL, username and password must be configured"
            )

        # Store the DHIS2 server URL without a trailing slash
        self.base_url = base_url.rstrip("/")

        # Create a reusable HTTP session
        self.session = requests.Session()

        # Configure authentication for all API requests
        self.session.auth = (username, password)

        # Set the default API request headers
        self.session.headers.update({
            "Accept": "application/json",
            "Content-Type": "application/json"
        })

        # Store the request timeout
        self.timeout = timeout

    # Test whether the DHIS2 server accepts our credentials
    def test_connection(self):

        # Request the authenticated user's profile
        response = self.session.get(
            f"{self.base_url}/api/me",
            timeout=self.timeout
        )

        # Raise an error if the request was unsuccessful
        response.raise_for_status()

        # Return the authenticated user's information
        return response.json()

    # Extract data values from a DHIS2 dataset
    def extract_data_value_set(
        self,
        dataset_id: str,
        period: str,
        organisation_unit_id: str,
        include_children: bool = True
    ):

        # Validate the required extraction parameters
        if not dataset_id or not period or not organisation_unit_id:
            raise ValueError(
                "Dataset ID, period and organisation unit are required"
            )

        # Prepare the parameters for the DHIS2 dataValueSets API
        params = {
            "dataSet": dataset_id,
            "period": period,
            "orgUnit": organisation_unit_id,
            "children": str(include_children).lower()
        }

        # Send a read-only GET request to DHIS2
        response = self.session.get(
            f"{self.base_url}/api/dataValueSets",
            params=params,
            timeout=self.timeout
        )

        # Stop execution if DHIS2 returns an HTTP error
        response.raise_for_status()

        # Convert the API response into a Python dictionary
        response_data = response.json()

        # Extract the individual data value records
        records = response_data.get("dataValues", [])

        # Convert the extracted records into a Pandas DataFrame
        extracted_df = pd.DataFrame(records)

        # Return an empty DataFrame if no observations were found
        if extracted_df.empty:
            return extracted_df

        # Add extraction metadata to every observation
        extracted_df["dataset_id"] = dataset_id
        extracted_df["period"] = period
        extracted_df["source_name"] = "dhis2"
        extracted_df["extracted_at"] = datetime.now(timezone.utc)

        # Standardise the original DHIS2 field names
        extracted_df.rename(columns={
            "dataElement": "data_element_id",
            "orgUnit": "organisation_unit_id",
            "categoryOptionCombo": "category_option_combo_id",
            "storedBy": "stored_by",
            "lastUpdated": "last_updated"
        }, inplace=True)

        # Return the prepared DataFrame without loading it into PostgreSQL
        return extracted_df

    # Extract DHIS2 data element metadata from the authenticated API.
    def extract_data_elements(self, page_size: int = 1000):

        # Request all available data elements with their names and value types.
        response = self.session.get(
            f"{self.base_url}/api/dataElements",
            params={
                "fields": "id,name,valueType,domainType",
                "paging": "false",
                "pageSize": page_size
            },
            timeout=self.timeout
        )

        # Raise an error if the metadata request fails.
        response.raise_for_status()

        # Read the returned data element records.
        records = response.json().get("dataElements", [])

        # Convert the metadata records into a DataFrame.
        metadata_df = pd.DataFrame(records)

        # Ensure the expected metadata columns exist.
        expected_columns = ["id", "name", "valueType", "domainType"]

        for column in expected_columns:
            if column not in metadata_df.columns:
                metadata_df[column] = pd.NA

        # Return the metadata in a consistent column order.
        return metadata_df[expected_columns]


    # Import data values into DHIS2 using the existing upload method
    def import_data_value_set(self, payload: dict):

        # Submit the payload using the existing import settings
        response = self.session.post(
            f"{self.base_url}/api/dataValueSets",
            params={
                "async": "false",
                "importStrategy": "CREATE_AND_UPDATE",
                "dryRun": "false"
            },
            json=payload,
            timeout=self.timeout,
        )

        # Raise an error if DHIS2 rejects the import request
        response.raise_for_status()

        # Return the DHIS2 import summary
        return response.json()
