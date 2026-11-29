
# ============================================================
# IMPORTS AND APPLICATION CONFIGURATION
# ============================================================

# Import Streamlit for building the web application.
import streamlit as st
import os

# Import pandas for handling uploaded datasets.
import pandas as pd

# Import Path for accessing project files and folders.
from pathlib import Path
from sqlalchemy import text
# Import SQLAlchemy tools for safe, read-only table retrieval.
from sqlalchemy import MetaData, Table, func, inspect, select

# Import the existing PostgreSQL warehouse connection.
from database.connection import warehouse_engine

# Import the environment configuration loader.
from dotenv import load_dotenv

# Identify the existing ETL project directory.
PROJECT_DIR = Path(__file__).resolve().parent

# Load database credentials and settings from the project .env file.
load_dotenv(PROJECT_DIR / ".env")

# Configure the Streamlit application before displaying other elements.
st.set_page_config(
    page_title="Data Integration Platform",
    page_icon="🔄",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================
# APPLICATION STYLING
# ============================================================

# Apply a consistent executive theme across the existing application.
st.markdown(
    """
    <style>
    /* Use a clean, light background and comfortable page spacing. */
    .stApp {
        background: #f4f7fb;
    }

    .block-container {
        max-width: 1500px;
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }

    /* Give the sidebar a professional navy appearance. */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #102a43 0%, #173f5f 100%);
        border-right: 1px solid #244b69;
    }

    [data-testid="stSidebar"] * {
        color: #f4f8fc;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        color: #f4f8fc;
    }

    /* Style Streamlit metric cards as executive KPI cards. */
    [data-testid="stMetric"] {
        background: #ffffff;
        padding: 18px 20px;
        border-radius: 13px;
        border: 1px solid #e2eaf2;
        box-shadow: 0 3px 12px rgba(16, 42, 67, 0.06);
    }

    [data-testid="stMetricLabel"] {
        color: #526579;
        font-weight: 600;
    }

    [data-testid="stMetricValue"] {
        color: #102a43;
        font-weight: 750;
    }

    /* Create a reusable executive banner for the application header. */
    .executive-hero {
        background: linear-gradient(115deg, #102a43 0%, #1d5278 65%, #2876a5 100%);
        padding: 26px 30px;
        border-radius: 18px;
        margin: 0 0 24px 0;
        box-shadow: 0 8px 22px rgba(16, 42, 67, 0.13);
    }

    .executive-hero .eyebrow {
        color: #b9d8ee;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 1.5px;
        text-transform: uppercase;
        margin-bottom: 8px;
    }

    .executive-hero .hero-title {
        color: #ffffff;
        font-size: 1.9rem;
        line-height: 1.2;
        font-weight: 750;
        margin: 0 0 8px 0;
    }

    .executive-hero .hero-subtitle {
        color: #e0edf7;
        font-size: 0.98rem;
        margin: 0;
    }

    /* Give section headings a consistent executive style. */
    h1, h2, h3 {
        color: #17324d;
        letter-spacing: -0.35px;
    }

    /* Style workflow and component panels. */
    .executive-card {
        background: #ffffff;
        border: 1px solid #e2eaf2;
        border-radius: 14px;
        padding: 18px 20px;
        min-height: 112px;
        box-shadow: 0 3px 12px rgba(16, 42, 67, 0.045);
        margin-bottom: 12px;
    }

    .executive-card h4 {
        color: #17324d;
        font-size: 1rem;
        margin: 0 0 8px 0;
    }

    .executive-card p {
        color: #607286;
        font-size: 0.9rem;
        margin: 0;
        line-height: 1.5;
    }

    .section-caption {
        color: #607286;
        font-size: 0.92rem;
        margin-top: -8px;
        margin-bottom: 16px;
    }

    /* Make data tables and expanders visually consistent. */
    [data-testid="stDataFrame"] {
        border: 1px solid #e2eaf2;
        border-radius: 10px;
        overflow: hidden;
    }

    [data-testid="stExpander"] {
        border: 1px solid #e2eaf2;
        border-radius: 10px;
        background: #ffffff;
    }

    /* Use a clear primary action colour. */
    .stButton > button[kind="primary"],
    .stDownloadButton > button {
        border-radius: 9px;
        font-weight: 650;
    }

    /* Keep status messages readable and softly rounded. */
    [data-testid="stAlert"] {
        border-radius: 10px;
    }

    /* Adjust the executive banner for smaller screens. */
    @media (max-width: 700px) {
        .executive-hero {
            padding: 20px;
        }

        .executive-hero .hero-title {
            font-size: 1.45rem;
        }
    }
    </style>
    """,
    unsafe_allow_html=True
)

# ============================================================
# SIDEBAR AND NAVIGATION
# ============================================================

# Display the platform identity in the sidebar.
st.sidebar.markdown("## 🔄 Data Integration")
st.sidebar.caption("Multi-source ETL Platform")

# Add a visual separator.
st.sidebar.divider()

# Create navigation while preserving the existing page names.
page = st.sidebar.radio(
    "NAVIGATION",
    [
        "Dashboard",
        "Data Ingestion",
        "Data Retrieval",
        "ETL Monitoring"
    ]
)

# Display the current platform version in the sidebar.
st.sidebar.divider()
st.sidebar.caption("Local Data Warehouse")
st.sidebar.caption("Version 1.0")

# ============================================================
# MAIN APPLICATION HEADER
# ============================================================

# Display a professional executive banner without changing navigation.
st.markdown(
    """
    <div class="executive-hero">
        <div class="eyebrow">Data Operations • Executive Workspace</div>
        <div class="hero-title">Data Integration &amp; ETL Platform</div>
        <p class="hero-subtitle">
            Multi-source integration, PostgreSQL warehouse management
            and end-to-end pipeline monitoring
        </p>
    </div>
    """,
    unsafe_allow_html=True
)

# ============================================================
# DASHBOARD PAGE
# ============================================================

if page == "Dashboard":

    # Display the executive dashboard introduction.
    st.header("Executive Overview")
    st.markdown(
        '<p class="section-caption">A high-level view of platform readiness and ETL activity.</p>',
        unsafe_allow_html=True
    )

    # Read live execution totals from the existing audit table.
    # If the audit table is temporarily unavailable, the rest of the dashboard still loads.
    dashboard_metrics = {
        "total_runs": 0,
        "successful_runs": 0,
        "failed_runs": 0,
        "records_read": 0,
        "records_loaded": 0
    }

    dashboard_engine = None

    try:
        dashboard_engine = warehouse_engine()

        with dashboard_engine.connect() as connection:
            audit_result = connection.execute(text("""
                SELECT
                    COUNT(*) AS total_runs,
                    COUNT(*) FILTER (
                        WHERE LOWER(status) = 'success'
                    ) AS successful_runs,
                    COUNT(*) FILTER (
                        WHERE LOWER(status) IN ('failed', 'failure', 'error')
                    ) AS failed_runs,
                    COALESCE(SUM(records_read), 0) AS records_read,
                    COALESCE(SUM(records_loaded), 0) AS records_loaded
                FROM audit.integration_runs;
            """)).mappings().one()

            dashboard_metrics = {
                key: int(audit_result[key] or 0)
                for key in dashboard_metrics
            }

    except Exception as dashboard_error:
        # Keep the dashboard usable even if audit statistics cannot be retrieved.
        st.info(
            "Live audit statistics are temporarily unavailable. "
            "The platform overview is still available."
        )

    finally:
        # Release the dashboard's database connection pool.
        if dashboard_engine is not None:
            dashboard_engine.dispose()

    # Calculate the success rate from the actual audit records.
    dashboard_success_rate = (
        dashboard_metrics["successful_runs"]
        / dashboard_metrics["total_runs"] * 100
        if dashboard_metrics["total_runs"] > 0
        else 0
    )

    # Display executive KPI cards.
    st.subheader("Platform Performance")
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)

    with kpi1:
        st.metric(
            "Configured Data Sources",
            "4",
            help="DHIS2, CSV, Excel and REST API demonstration sources."
        )

    with kpi2:
        st.metric(
            "Total ETL Executions",
            f"{dashboard_metrics['total_runs']:,}"
        )

    with kpi3:
        st.metric(
            "ETL Success Rate",
            f"{dashboard_success_rate:.1f}%",
            help="Calculated from the existing audit.integration_runs table."
        )

    with kpi4:
        st.metric(
            "Failed Executions",
            f"{dashboard_metrics['failed_runs']:,}"
        )

    # Display the record-processing totals from the same audit source.
    record_col1, record_col2, record_col3 = st.columns(3)

    with record_col1:
        st.metric(
            "Records Read",
            f"{dashboard_metrics['records_read']:,}"
        )

    with record_col2:
        st.metric(
            "Records Loaded",
            f"{dashboard_metrics['records_loaded']:,}"
        )

    with record_col3:
        st.metric(
            "Supported File Formats",
            "2",
            help="CSV and Excel."
        )

    st.divider()

    # Show the platform's existing technical components.
    st.subheader("Platform Readiness")
    st.markdown(
        '<p class="section-caption">Availability of the main application components.</p>',
        unsafe_allow_html=True
    )

    components = [
        ("Connectors", "connectors"),
        ("Database", "database"),
        ("ETL Engine", "etl"),
        ("Configuration", "config"),
        ("Execution Logs", "logs"),
        ("Main Application", "main.py")
    ]

    component_columns = st.columns(3)

    for index, (label, component) in enumerate(components):

        # Check the real project path rather than assuming that a component exists.
        component_exists = (PROJECT_DIR / component).exists()

        with component_columns[index % 3]:
            if component_exists:
                st.success(f"✓ {label} available")
            else:
                st.warning(f"Not found: {label}")

    st.divider()

    # Present the existing workflows as clean visual cards.
    st.subheader("Platform Workflows")
    st.markdown(
        '<p class="section-caption">Choose a workflow from the sidebar to continue.</p>',
        unsafe_allow_html=True
    )

    workflow_col1, workflow_col2 = st.columns(2)

    with workflow_col1:
        st.markdown(
            """
            <div class="executive-card">
                <h4>📥 Data Ingestion</h4>
                <p>Upload CSV and Excel datasets, validate records and load them into PostgreSQL staging.</p>
            </div>
            <div class="executive-card">
                <h4>🔎 Data Retrieval</h4>
                <p>Browse, retrieve and export information from connected warehouse tables.</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    with workflow_col2:
        st.markdown(
            """
            <div class="executive-card">
                <h4>⚙️ ETL Processing</h4>
                <p>Use the existing ETL engine to extract, transform, validate and load data.</p>
            </div>
            <div class="executive-card">
                <h4>📊 ETL Monitoring</h4>
                <p>Review execution history, processing results and audit information.</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    # Display the warehouse technology as a simple platform status panel.
    st.divider()
    status_col1, status_col2 = st.columns([2, 1])

    with status_col1:
        st.markdown("**Warehouse technology**")
        st.markdown("PostgreSQL")

    with status_col2:
        st.markdown("**Application version**")
        st.markdown("Version 1.0")

# ============================================================
# DATA INGESTION PAGE
# ============================================================

elif page == "Data Ingestion":

    # Display the ingestion page heading.
    st.header("Data Ingestion")

    # Allow users to select the ingestion workflow.
    ingestion_mode = st.radio(
        "Choose an ingestion workflow",
        ["Health Demo Ingestion", "Generic Dataset Ingestion"],
        horizontal=True,
        key="ingestion_mode"
    )

    if ingestion_mode == "Generic Dataset Ingestion":

        # Import the tested generic ETL functions.
        from etl.generic_pipeline import (
            run_generic_pipeline,
            load_generic_results
        )

        # Provide a separate uploader for generic datasets.
        generic_file = st.file_uploader(
            "Select any CSV or Excel dataset",
            type=["csv", "xlsx", "xls"],
            key="generic_dataset_upload"
        )

        if generic_file is not None:

            # Display the uploaded file information.
            st.subheader("Selected Dataset")
            st.write("Filename:", generic_file.name)
            st.write("File size:", f"{generic_file.size:,} bytes")

            try:

                # Read the uploaded CSV or Excel dataset.
                if generic_file.name.lower().endswith(".csv"):
                    uploaded_df = pd.read_csv(
                        generic_file,
                        dtype=str,
                        keep_default_na=False
                    )
                else:
                    uploaded_df = pd.read_excel(
                        generic_file,
                        dtype=str,
                        keep_default_na=False
                    )

                # Prevent processing an empty dataset.
                if uploaded_df.empty:
                    st.error("The uploaded dataset contains no records.")

                else:

                    # Configure optional DHIS2 metadata-aware cleaning.
                    st.subheader("Optional DHIS2 Metadata Configuration")

                    use_dhis2_metadata = st.checkbox(
                        "Use live DHIS2 metadata for cleaning",
                        value=False,
                        key="generic_use_dhis2_metadata"
                    )

                    # Keep metadata disabled for ordinary datasets by default.
                    dhis2_value_types = None

                    if use_dhis2_metadata:

                        # Allow the user to refresh the cached metadata.
                        if st.button(
                            "Refresh DHIS2 Metadata",
                            key="refresh_generic_dhis2_metadata"
                        ):
                            st.session_state.pop(
                                "generic_dhis2_value_types",
                                None
                            )
                            st.session_state.pop(
                                "generic_dhis2_metadata_count",
                                None
                            )

                        # Retrieve metadata only when it is not already cached.
                        if "generic_dhis2_value_types" not in st.session_state:

                            try:
                                # Import the existing authenticated DHIS2 connector.
                                from connectors.dhis2 import DHIS2Client

                                # Reuse the project's existing environment settings.
                                with st.spinner("Retrieving DHIS2 metadata..."):
                                    dhis_client = DHIS2Client(
                                        os.getenv("DHIS2_BASE_URL", ""),
                                        os.getenv("DHIS2_USERNAME", ""),
                                        os.getenv("DHIS2_PASSWORD", ""),
                                        int(os.getenv("DHIS2_TIMEOUT", "60"))
                                    )

                                    # Retrieve data element metadata from DHIS2.
                                    metadata_df = dhis_client.extract_data_elements()

                                    # Build the data element ID to value type lookup.
                                    metadata_lookup = (
                                        metadata_df
                                        .dropna(subset=["id", "valueType"])
                                        .set_index("id")["valueType"]
                                        .to_dict()
                                    )

                                    # Build a separate data element ID to name lookup.
                                    metadata_names = (
                                        metadata_df
                                        .dropna(subset=["id", "name"])
                                        .set_index("id")["name"]
                                        .to_dict()
                                    )

                                # Save the value-type lookup in the current session.
                                st.session_state["generic_dhis2_value_types"] = (
                                    metadata_lookup
                                )

                                # Save readable data-element names in the session.
                                st.session_state["generic_dhis2_element_names"] = (
                                    metadata_names
                                )
                                st.session_state["generic_dhis2_metadata_count"] = (
                                    len(metadata_lookup)
                                )

                            except Exception as metadata_error:
                                st.error(
                                    "Could not retrieve DHIS2 metadata: "
                                    f"{metadata_error}"
                                )

                        # Pass the cached metadata lookup to the pipeline.
                        if "generic_dhis2_value_types" in st.session_state:
                            dhis2_value_types = st.session_state[
                                "generic_dhis2_value_types"
                            ]

                            # Recover data-element names for older cached sessions.
                            if "generic_dhis2_element_names" not in st.session_state:
                                try:
                                    # Import the DHIS2 connector independently.
                                    from connectors.dhis2 import DHIS2Client

                                    # Create a fresh client using environment credentials.
                                    fallback_client = DHIS2Client(
                                        os.getenv("DHIS2_URL", ""),
                                        os.getenv("DHIS2_USERNAME", ""),
                                        os.getenv("DHIS2_PASSWORD", ""),
                                        int(os.getenv("DHIS2_TIMEOUT", "60"))
                                    )

                                    # Retrieve data-element metadata with the new client.
                                    metadata_df = fallback_client.extract_data_elements()

                                    # Build the data-element ID-to-name lookup.
                                    st.session_state['generic_dhis2_element_names'] = (
                                        metadata_df
                                        .dropna(subset=['id', 'name'])
                                        .set_index('id')['name']
                                        .to_dict()
                                    )
                                except Exception as metadata_error:
                                    # Keep the ETL pipeline usable if names cannot be retrieved.
                                    st.warning(
                                        f'Data-element names could not be loaded: {metadata_error}'
                                    )


                            st.success(
                                "DHIS2 metadata loaded: "
                                f"{st.session_state['generic_dhis2_metadata_count']:,} "
                                "data elements available."
                            )
                        else:
                            st.warning(
                                "DHIS2 metadata is not available. "
                                "The dataset will use generic cleaning rules."
                            )

                    # Configure which columns must contain values.
                    st.subheader("Required Fields Configuration")

                    # Let users choose whether to enforce mandatory fields.
                    use_required_fields = st.checkbox(
                        "Specify mandatory columns for this dataset",
                        value=False,
                        key="generic_required_fields_enabled"
                    )

                    # No selected mandatory fields means skip missing-value checks.
                    required_columns = []

                    if use_required_fields:

                        # Let the user select mandatory columns.
                        required_columns = st.multiselect(
                            "Select columns that must contain values",
                            options=uploaded_df.columns.tolist(),
                            default=[],
                            help=(
                                "Only selected columns will be checked "
                                "for missing values. Other quality checks "
                                "will continue running."
                            ),
                            key="generic_required_fields"
                        )

                        # Explain the selection to the user.
                        st.info(
                            f"Required columns selected: {len(required_columns)}"
                        )

                    # Run the generic profiling, cleaning and validation engine.
                    with st.spinner("Profiling, cleaning and validating dataset..."):
                        generic_result = run_generic_pipeline(
                            uploaded_df,
                            source_name=generic_file.name,
                            required_columns=required_columns,
                            dhis2_value_types=dhis2_value_types
                        )

                    # Extract the processing summary.
                    summary = generic_result["summary"]

                    # Display the main dataset metrics.
                    st.subheader("Dataset Processing Summary")

                    metric1, metric2, metric3, metric4 = st.columns(4)

                    metric1.metric(
                        "Original Records",
                        summary["original_rows"]
                    )
                    metric2.metric(
                        "Cleaned Records",
                        summary["cleaned_rows"]
                    )
                    metric3.metric(
                        "Profile Issues",
                        summary["profile_issues"]
                    )
                    metric4.metric(
                        "Validation Issues",
                        summary["validation_issues"]
                    )

                    # Display the current review status.
                    if summary["pipeline_status"] == "review_required":
                        st.warning("Review required before warehouse promotion.")
                    else:
                        st.success("Dataset is ready for review.")

                    # Provide tabs for inspecting the source and cleaned data.
                    original_tab, cleaned_tab = st.tabs([
                        "Original Dataset",
                        "Cleaned Dataset"
                    ])

                    with original_tab:
                        st.dataframe(
                            generic_result["original_data"].head(100),
                            use_container_width=True
                        )

                    with cleaned_tab:
                        st.dataframe(
                            generic_result["cleaned_data"].head(100),
                            use_container_width=True
                        )

                    # Display the original profiling report.
                    with st.expander("Data Profiling Report"):
                        st.json(generic_result["profile"]["summary"])

                        st.write("Detected quality issues")
                        st.dataframe(
                            generic_result["profile"]["issues"],
                            use_container_width=True
                        )

                    # Display the cleaning actions.
                    with st.expander("Data Cleaning Report"):
                        st.dataframe(
                            generic_result["cleaning_report"],
                            use_container_width=True
                        )

                    # Display the validation results.
                    with st.expander("Data Validation Report"):
                        st.json(generic_result["validation"]["summary"])

                        st.dataframe(
                            generic_result["validation"]["issues"],
                            use_container_width=True
                        )

                    # Investigate numeric outliers separately for each DHIS2 data element.
                    st.subheader("DHIS2 Numeric Outlier Investigation")

                    st.caption(
                        "Each numeric data element is assessed independently using the IQR method. "
                        "Possible outliers are flagged for review, not automatically removed."
                    )

                    # Retrieve the original records and cached DHIS2 metadata.
                    outlier_source = generic_result["original_data"].copy()
                    outlier_value_types = dhis2_value_types or {}
                    outlier_element_names = st.session_state.get(
                        "generic_dhis2_element_names", {}
                    )

                    # Identify the value and data-element identifier columns.
                    outlier_column_lookup = {
                        str(column).strip().lower(): column
                        for column in outlier_source.columns
                    }

                    value_column = outlier_column_lookup.get("value")
                    element_column = next(
                        (
                            outlier_column_lookup[name]
                            for name in ("data_element", "dataelement")
                            if name in outlier_column_lookup
                        ),
                        None
                    )

                    # Restrict the investigation to supported numeric DHIS2 types.
                    numeric_value_types = {
                        "NUMBER", "PERCENTAGE", "INTEGER",
                        "INTEGER_POSITIVE", "INTEGER_ZERO_OR_POSITIVE",
                        "INTEGER_NEGATIVE"
                    }

                    outlier_report_rows = []

                    if (
                        outlier_value_types
                        and value_column is not None
                        and element_column is not None
                    ):
                        # Match source data-element IDs against the metadata lookup.
                        outlier_source["_analysis_element_id"] = (
                            outlier_source[element_column].astype(str).str.strip()
                        )

                        outlier_source["_analysis_value_type"] = (
                            outlier_source["_analysis_element_id"]
                            .map(outlier_value_types)
                            .astype("string")
                            .str.upper()
                        )

                        # Keep only rows belonging to numeric data elements.
                        numeric_rows = outlier_source.loc[
                            outlier_source["_analysis_value_type"].isin(numeric_value_types)
                        ].copy()

                        # Convert values temporarily; original source values remain unchanged.
                        numeric_rows["_analysis_numeric_value"] = pd.to_numeric(
                            numeric_rows[value_column],
                            errors="coerce"
                        )

                        # Exclude missing or unparseable values from statistical calculations.
                        numeric_rows = numeric_rows.dropna(
                            subset=["_analysis_numeric_value"]
                        )

                        # Calculate separate IQR statistics for each data element.
                        for element_id, element_data in numeric_rows.groupby(
                            "_analysis_element_id"
                        ):
                            values = element_data["_analysis_numeric_value"]
                            observation_count = len(values)

                            # Initialize statistics when there are too few observations.
                            q1 = None
                            q3 = None
                            iqr = None
                            lower_bound = None
                            upper_bound = None
                            outlier_count = 0

                            # Use the same minimum sample size and IQR rule as the profiler.
                            if observation_count >= 4:
                                q1 = values.quantile(0.25)
                                q3 = values.quantile(0.75)
                                iqr = q3 - q1

                                # Calculate bounds only when the IQR is meaningful.
                                if iqr > 0:
                                    lower_bound = q1 - (1.5 * iqr)
                                    upper_bound = q3 + (1.5 * iqr)

                                    # Count observations outside the element-specific bounds.
                                    outlier_count = int((
                                        (values < lower_bound)
                                        | (values > upper_bound)
                                    ).sum())

                            # Resolve a readable name, falling back to the element ID.
                            element_name = outlier_element_names.get(
                                element_id, element_id
                            )

                            # Calculate the percentage of observations flagged for review.
                            outlier_percentage = (
                                (outlier_count / observation_count) * 100
                                if observation_count else 0
                            )

                            # Add one summary row for this data element.
                            outlier_report_rows.append({
                                "Data Element": element_name,
                                "Data Element ID": element_id,
                                "Value Type": element_data["_analysis_value_type"].iloc[0],
                                "Numeric Observations": observation_count,
                                "Minimum": values.min(),
                                "Median": values.median(),
                                "Maximum": values.max(),
                                "Q1": q1,
                                "Q3": q3,
                                "IQR": iqr,
                                "Lower IQR Bound": lower_bound,
                                "Upper IQR Bound": upper_bound,
                                "Possible Outliers": outlier_count,
                                "Outlier Percentage": round(outlier_percentage, 2)
                            })

                    # Display the diagnostic results or explain why they are unavailable.
                    if outlier_report_rows:
                        outlier_report = pd.DataFrame(outlier_report_rows)

                        # Put elements with the most flagged observations first.
                        outlier_report = outlier_report.sort_values(
                            by=["Possible Outliers", "Numeric Observations"],
                            ascending=[False, False]
                        )

                        total_element_outliers = int(
                            outlier_report["Possible Outliers"].sum()
                        )

                        total_elements_reviewed = len(outlier_report)

                        outlier_metric1, outlier_metric2 = st.columns(2)
                        outlier_metric1.metric(
                            "Numeric Data Elements", total_elements_reviewed
                        )
                        outlier_metric2.metric(
                            "Possible Outliers", f"{total_element_outliers:,}"
                        )

                        # Display the element-level statistical investigation.
                        st.dataframe(
                            outlier_report,
                            use_container_width=True,
                            hide_index=True
                        )

                        # Build a record-level report using the same element-specific IQR rule.
                        record_outlier_frames = []

                        for element_id, element_data in numeric_rows.groupby(
                            "_analysis_element_id"
                        ):
                            # Retrieve the numeric observations for this data element.
                            element_values = element_data["_analysis_numeric_value"]

                            # Apply the same minimum observation and IQR requirements.
                            if len(element_values) >= 4:
                                record_q1 = element_values.quantile(0.25)
                                record_q3 = element_values.quantile(0.75)
                                record_iqr = record_q3 - record_q1

                                if record_iqr > 0:
                                    # Calculate the element-specific statistical boundaries.
                                    record_lower = record_q1 - (1.5 * record_iqr)
                                    record_upper = record_q3 + (1.5 * record_iqr)

                                    # Select records outside either statistical boundary.
                                    record_mask = (
                                        (element_values < record_lower)
                                        | (element_values > record_upper)
                                    )

                                    flagged_records = element_data.loc[
                                        record_mask
                                    ].copy()

                                    if not flagged_records.empty:
                                        # Attach readable metadata and investigation results.
                                        flagged_records["Data Element"] = (
                                            outlier_element_names.get(
                                                element_id, element_id
                                            )
                                        )
                                        flagged_records["Data Element ID"] = element_id
                                        flagged_records["Value Type"] = (
                                            element_data[
                                                "_analysis_value_type"
                                            ].iloc[0]
                                        )
                                        flagged_records["Numeric Value"] = (
                                            flagged_records[
                                                "_analysis_numeric_value"
                                            ]
                                        )
                                        flagged_records["Lower IQR Bound"] = record_lower
                                        flagged_records["Upper IQR Bound"] = record_upper

                                        # Explain whether each value is unusually low or high.
                                        flagged_records["Outlier Direction"] = (
                                            flagged_records[
                                                "_analysis_numeric_value"
                                            ].map(
                                                lambda value: (
                                                    "Below lower bound"
                                                    if value < record_lower
                                                    else "Above upper bound"
                                                )
                                            )
                                        )

                                        record_outlier_frames.append(flagged_records)

                        # Display the detailed investigation when flagged records exist.
                        if record_outlier_frames:
                            record_outlier_report = pd.concat(
                                record_outlier_frames,
                                ignore_index=True
                            )

                            # Resolve the original period and organisation-unit columns.
                            period_column = outlier_column_lookup.get("period")
                            org_unit_column = (
                                outlier_column_lookup.get("orgunit")
                                or outlier_column_lookup.get("organisationunit")
                                or outlier_column_lookup.get("organisation_unit")
                            )

                            # Select useful original fields while retaining the recorded value.
                            detail_columns = [
                                "Data Element",
                                "Data Element ID",
                                "Value Type"
                            ]

                            if period_column is not None:
                                detail_columns.append(period_column)

                            if org_unit_column is not None:
                                detail_columns.append(org_unit_column)

                            # Include DHIS2 category disaggregation identifiers.
                            category_column = outlier_column_lookup.get(
                                "categoryoptioncombo"
                            )
                            attribute_column = outlier_column_lookup.get(
                                "attributeoptioncombo"
                            )

                            if category_column is not None:
                                detail_columns.append(category_column)

                            if attribute_column is not None:
                                detail_columns.append(attribute_column)

                            detail_columns.extend([
                                value_column,
                                "Numeric Value",
                                "Lower IQR Bound",
                                "Upper IQR Bound",
                                "Outlier Direction"
                            ])

                            # Remove duplicate column names while preserving their order.
                            detail_columns = list(dict.fromkeys(detail_columns))

                            # Sort records by data element and numeric value.
                            record_outlier_report = record_outlier_report.sort_values(
                                ["Data Element", "Numeric Value"],
                                ascending=[True, True]
                            )

                            st.subheader("Individual Outlier Records")

                            st.caption(
                                f"{len(record_outlier_report):,} individual records "
                                "were flagged by the element-specific IQR analysis."
                            )

                            # Show a manageable preview while retaining the complete report.
                            st.dataframe(
                                record_outlier_report[detail_columns].head(500),
                                use_container_width=True,
                                hide_index=True
                            )

                            # Allow users to download every flagged record for further review.
                            st.download_button(
                                "Download All Outlier Records (CSV)",
                                data=record_outlier_report[
                                    detail_columns
                                ].to_csv(index=False).encode("utf-8"),
                                file_name="dhis2_numeric_outlier_records.csv",
                                mime="text/csv",
                                key="download_dhis2_outlier_records"
                            )

                        else:
                            st.success(
                                "No individual records exceeded the calculated "
                                "IQR boundaries."
                            )

                        st.info(
                            "These are statistical review flags, not confirmed data errors. "
                            "Investigate the relevant data elements and facilities before deciding "
                            "whether any observation requires correction."
                        )
                    elif not outlier_value_types:
                        st.warning(
                            "DHIS2 metadata is unavailable. Enable metadata retrieval to investigate outliers."
                        )
                    else:
                        st.warning(
                            "The required value or data-element identifier column was not found, "
                            "or no numeric observations were available for analysis."
                        )

                    st.divider()
                    st.subheader("PostgreSQL Generic Staging")

                    st.info(
                        "Saving stores both original and cleaned records, "
                        "together with their quality reports. This is a staging "
                        "operation, not approval for production warehouse loading."
                    )

                    # Require an explicit user action before database ingestion.
                    if st.button(
                        "Save Dataset to PostgreSQL Staging",
                        type="primary",
                        key="save_generic_dataset"
                    ):

                        try:

                            # Reuse the application's existing warehouse connection.
                            with st.spinner("Saving dataset and reports to PostgreSQL..."):
                                generic_engine = warehouse_engine()

                                database_result = load_generic_results(
                                    engine=generic_engine,
                                    pipeline_result=generic_result,
                                    source_name=generic_file.name
                                )

                            # Confirm the database ingestion.
                            st.success("Generic dataset saved successfully.")

                            # Display the database ingestion details.
                            st.write("Ingestion ID:", database_result["ingestion_id"])
                            st.write(
                                "Original records saved:",
                                database_result["original_records_saved"]
                            )
                            st.write(
                                "Cleaned records saved:",
                                database_result["cleaned_records_saved"]
                            )
                            st.write(
                                "Quality reports saved:",
                                database_result["quality_reports_saved"]
                            )
                            st.write(
                                "Database loaded:",
                                database_result["database_loaded"]
                            )

                            # Preserve the pipeline review status.
                            if summary["pipeline_status"] == "review_required":
                                st.warning(
                                    "This ingestion remains review_required. "
                                    "It has not been promoted to curated warehouse tables."
                                )

                            # Keep detailed results available for administrators.
                            with st.expander("Administrator: Ingestion Details"):
                                st.json(database_result)

                        except Exception as error:
                            st.error(f"Generic database ingestion failed: {error}")

            except Exception as error:
                st.error(f"Unable to process the uploaded dataset: {error}")

    else:

        st.write(
            "Upload CSV or Excel files, validate the records "
            "and load them into PostgreSQL staging."
        )

        # Import the existing ETL pipeline.
        from etl.file_pipeline import run_file_pipeline

        # Identify the incoming-data directory.
        incoming_dir = PROJECT_DIR / "data" / "incoming"

        # Create the incoming-data directory if necessary.
        incoming_dir.mkdir(parents=True, exist_ok=True)

        # Allow users to upload supported files.
        uploaded_file = st.file_uploader(
            "Select a CSV or Excel file",
            type=["csv", "xlsx", "xls"]
        )

        # Process the uploaded file.
        if uploaded_file is not None:

            # Display the selected file details.
            st.subheader("Selected File")
            st.write("Filename:", uploaded_file.name)
            st.write("File size:", f"{uploaded_file.size:,} bytes")

            try:

                # Read the uploaded file for an initial preview.
                if uploaded_file.name.lower().endswith(".csv"):

                    # Read CSV data.
                    df = pd.read_csv(
                        uploaded_file,
                        dtype=str,
                        keep_default_na=False
                    )

                else:

                    # Read Excel data.
                    df = pd.read_excel(
                        uploaded_file,
                        dtype=str
                    )

                # Standardise column names for preview.
                df.columns = [
                    str(column).strip().lower().replace(" ", "_")
                    for column in df.columns
                ]

                # Display the dataset preview.
                st.subheader("Dataset Preview")

                col1, col2, col3 = st.columns(3)

                col1.metric("Total Records", len(df))
                col2.metric("Total Columns", len(df.columns))
                col3.metric(
                    "Missing Values",
                    int(df.isna().sum().sum())
                )

                st.dataframe(
                    df.head(20),
                    use_container_width=True
                )

                # Define the columns required by the existing file pipeline.
                required_columns = [
                    "facility_id",
                    "facility_name",
                    "region",
                    "reporting_month",
                    "population",
                    "tb_cases",
                    "hiv_tests",
                    "positive_results"
                ]

                # Identify missing required columns.
                missing_columns = [
                    column for column in required_columns
                    if column not in df.columns
                ]

                # Display the validation result.
                st.subheader("Initial Validation")

                if missing_columns:

                    # Explain which required columns are absent.
                    st.error(
                        "Missing required columns: "
                        + ", ".join(missing_columns)
                    )

                else:

                    # Confirm that the required column names are present.
                    st.success(
                        "All eight required columns are present."
                    )

                    # Explain that full row validation happens in the ETL engine.
                    st.info(
                        "The existing ETL pipeline will perform "
                        "the full record validation before loading."
                    )

                # Load records only when required columns are present.
                if not missing_columns:

                    st.divider()

                    st.subheader("Load into PostgreSQL Staging")

                    # Ask for explicit confirmation before database loading.
                    if st.button(
                        "Load Data into Staging",
                        type="primary"
                    ):

                        # Preserve the original filename and extension.
                        temporary_file = incoming_dir / (
                            "streamlit_upload"
                            + Path(uploaded_file.name).suffix.lower()
                        )

                        try:

                            # Save the uploaded bytes temporarily.
                            temporary_file.write_bytes(
                                uploaded_file.getvalue()
                            )

                            # Run the existing ETL pipeline.
                            with st.spinner(
                                "Running the existing ETL pipeline..."
                            ):


                                result = run_file_pipeline(
                                    str(temporary_file)
                                )

                            # Display the pipeline completion status.
                            st.success(
                                "Data ingestion completed successfully."
                            )

                            # Display the main processing metrics.
                            col1, col2, col3, col4 = st.columns(4)

                            with col1:
                                st.metric(
                                    "Records Read",
                                    result["records_read"]
                                )

                            with col2:
                                st.metric(
                                    "New Records Loaded",
                                    result["records_loaded"]
                                )

                            with col3:
                                st.metric(
                                    "Invalid Records",
                                    result["records_invalid"]
                                )

                            with col4:
                                st.metric(
                                    "Duplicate Records Skipped",
                                    result["records_skipped"]
                                )

                            # Explain the processing outcome.
                            st.subheader("Processing Summary")

                            if result["records_loaded"] > 0:
                                st.write(
                                    f"Successfully inserted "
                                    f"{result['records_loaded']} new records "
                                    "into PostgreSQL staging."
                                )

                            if result["records_invalid"] > 0:
                                st.warning(
                                    f"{result['records_invalid']} records "
                                    "were rejected because they failed validation."
                                )

                            if result["records_skipped"] > 0:
                                st.info(
                                    f"{result['records_skipped']} valid records "
                                    "were skipped because matching records "
                                    "already exist in the staging table."
                                )

                            if (
                                result["records_loaded"] == 0
                                and result["records_invalid"] == 0
                                and result["records_skipped"] == 0
                            ):
                                st.info(
                                    "The file contained no records to process."
                                )

                            # Display the audit logging status.
                            if result["audit_logged"]:
                                st.success(
                                    "Execution successfully recorded "
                                    "in the warehouse audit log."
                                )
                            else:
                                st.warning(
                                    "The execution audit was not confirmed."
                                )

                            # Keep technical details available to administrators.
                            with st.expander("Administrator: ETL Execution Details"):
                                st.json(result)

                        except Exception as error:

                            # Display any pipeline or database error.
                            st.error(
                                f"ETL ingestion failed: {error}"
                            )

                        finally:

                            # Delete the temporary uploaded file.
                            if temporary_file.exists():
                                temporary_file.unlink()

            except Exception as error:

                # Display file-reading or preview errors.
                st.error(
                    f"Unable to inspect the uploaded file: {error}"
                )


# DATA RETRIEVAL PAGE
# ============================================================

elif page == "Data Retrieval":

    # Display the Data Retrieval page heading.
    st.header("Data Retrieval")

    st.write(
        "Browse, retrieve and export records "
        "from your PostgreSQL data warehouse."
    )

    # Connect to the existing warehouse.
    try:
        engine = warehouse_engine()

        # Discover schemas and tables without changing database contents.
        with engine.connect() as connection:

            inspector = inspect(connection)

            # Exclude PostgreSQL system schemas.
            excluded_schemas = {
                "information_schema",
                "pg_catalog"
            }

            # Include only schemas that contain tables.
            available_schemas = [
                schema
                for schema in inspector.get_schema_names()
                if schema not in excluded_schemas
                and inspector.get_table_names(schema=schema)
            ]

        # Allow the user to choose a schema.
        if available_schemas:

            preferred_order = [
                "analytics",
                "marts",
                "warehouse",
                "staging",
                "raw",
                "audit"
            ]

            # Present the preferred schemas first.
            available_schemas.sort(
                key=lambda item: (
                    preferred_order.index(item)
                    if item in preferred_order
                    else len(preferred_order)
                )
            )

            selected_schema = st.selectbox(
                "Select database schema",
                available_schemas
            )

            # Retrieve the available tables for the selected schema.
            with engine.connect() as connection:
                inspector = inspect(connection)

                available_tables = inspector.get_table_names(
                    schema=selected_schema
                )

            # Allow the user to choose a table.
            selected_table = st.selectbox(
                "Select database table",
                sorted(available_tables)
            )

            # Let the user control the maximum number of returned rows.
            row_limit = st.selectbox(
                "Maximum records to retrieve",
                [100, 500, 1000, 5000],
                index=1
            )

            st.caption(
                "Retrieval is read-only. A maximum row limit "
                "protects the warehouse from unnecessarily large queries."
            )

            # Execute the retrieval only when the button is clicked.
            if st.button(
                "Retrieve Records",
                type="primary"
            ):

                with st.spinner(
                    "Retrieving records from PostgreSQL..."
                ):

                    # Open a database connection.
                    with engine.connect() as connection:

                        # Reflect the selected existing database table.
                        metadata = MetaData()

                        table = Table(
                            selected_table,
                            metadata,
                            schema=selected_schema,
                            autoload_with=connection
                        )

                        # Count the total records in the selected table.
                        total_records = connection.execute(
                            select(func.count()).select_from(table)
                        ).scalar_one()

                        # Retrieve only the requested number of records.
                        retrieval_query = (
                            select(table)
                            .limit(row_limit)
                        )

                        retrieved_df = pd.read_sql_query(
                            retrieval_query,
                            connection
                        )

                    # Preserve results across Streamlit reruns.
                    st.session_state["retrieved_data"] = retrieved_df
                    st.session_state["retrieved_total"] = total_records
                    st.session_state["retrieved_schema"] = selected_schema
                    st.session_state["retrieved_table"] = selected_table
                    st.session_state["retrieved_limit"] = row_limit

            # Display results only when they match the current selection.
            if (
                "retrieved_data" in st.session_state
                and st.session_state.get("retrieved_schema") == selected_schema
                and st.session_state.get("retrieved_table") == selected_table
                and st.session_state.get("retrieved_limit") == row_limit
            ):

                result_df = st.session_state["retrieved_data"]
                total_records = st.session_state["retrieved_total"]

                st.subheader("Retrieved Data")

                # Display the retrieval statistics.
                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Total Records in Table",
                    f"{total_records:,}"
                )

                col2.metric(
                    "Records Retrieved",
                    f"{len(result_df):,}"
                )

                col3.metric(
                    "Columns",
                    len(result_df.columns)
                )

                # Explain whether the result is complete.
                if total_records > len(result_df):
                    st.info(
                        f"Showing {len(result_df):,} records "
                        f"out of {total_records:,}. "
                        "Increase the row limit to retrieve more."
                    )
                else:
                    st.success(
                        "All records in this table have been retrieved."
                    )

                # Display the retrieved records.
                st.dataframe(
                    result_df,
                    use_container_width=True,
                    hide_index=True
                )

                # Convert the retrieved data into a downloadable CSV file.
                csv_data = result_df.to_csv(
                    index=False
                ).encode("utf-8")

                # Provide the CSV export option.
                st.download_button(
                    label="Download Retrieved Data (CSV)",
                    data=csv_data,
                    file_name=f"{selected_schema}_{selected_table}.csv",
                    mime="text/csv"
                )

        else:
            st.warning(
                "No application schemas containing tables were found."
            )

    except Exception as error:
        # Display a useful error without exposing database credentials.
        st.error(
            f"Data retrieval failed: {error}"
        )

    finally:
        # Release database connection resources.
        if "engine" in locals():
            engine.dispose()


# ============================================================
# ETL MONITORING PAGE
# ============================================================

elif page == "ETL Monitoring":

    # Display the monitoring page heading.
    st.header("ETL Monitoring")

    st.write(
        "Monitor pipeline executions, processing performance "
        "and warehouse audit history."
    )

    # Locate the existing automated ETL log.
    log_file = PROJECT_DIR / "logs" / "automated_etl.log"

    try:
        # Connect to the existing PostgreSQL warehouse.
        engine = warehouse_engine()

        with engine.connect() as connection:

            # Retrieve cumulative execution statistics.
            summary_query = text("""
                SELECT
                    COUNT(*) AS total_runs,
                    COUNT(*) FILTER (
                        WHERE LOWER(status) = 'success'
                    ) AS successful_runs,
                    COUNT(*) FILTER (
                        WHERE LOWER(status) IN (
                            'failed', 'failure', 'error'
                        )
                    ) AS failed_runs,
                    COALESCE(SUM(records_read), 0) AS records_read,
                    COALESCE(SUM(records_loaded), 0) AS records_loaded
                FROM audit.integration_runs
            """)

            summary_df = pd.read_sql_query(
                summary_query,
                connection
            )

            # Retrieve the latest execution records.
            history_query = text("""
                SELECT
                    run_id,
                    source_name,
                    operation,
                    status,
                    records_read,
                    records_loaded,
                    started_at,
                    finished_at,
                    details
                FROM audit.integration_runs
                ORDER BY started_at DESC
                LIMIT 100
            """)

            history_df = pd.read_sql_query(
                history_query,
                connection
            )

            # Retrieve execution totals grouped by source.
            source_query = text("""
                SELECT
                    source_name,
                    COUNT(*) AS total_runs,
                    COUNT(*) FILTER (
                        WHERE LOWER(status) = 'success'
                    ) AS successful_runs,
                    COALESCE(SUM(records_read), 0) AS records_read,
                    COALESCE(SUM(records_loaded), 0) AS records_loaded
                FROM audit.integration_runs
                GROUP BY source_name
                ORDER BY source_name
            """)

            source_df = pd.read_sql_query(
                source_query,
                connection
            )

        # Extract the cumulative metrics.
        metrics = summary_df.iloc[0]

        total_runs = int(metrics["total_runs"])
        successful_runs = int(metrics["successful_runs"])
        failed_runs = int(metrics["failed_runs"])
        records_read = int(metrics["records_read"])
        records_loaded = int(metrics["records_loaded"])

        # Calculate the execution success rate.
        success_rate = (
            successful_runs / total_runs * 100
            if total_runs > 0
            else 0
        )

        st.subheader("Pipeline Performance")

        # Display the four primary monitoring metrics.
        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Total Executions",
            f"{total_runs:,}"
        )

        col2.metric(
            "Successful",
            f"{successful_runs:,}"
        )

        col3.metric(
            "Failed",
            f"{failed_runs:,}"
        )

        col4.metric(
            "Success Rate",
            f"{success_rate:.1f}%"
        )

        # Display record processing totals.
        st.subheader("Record Processing Summary")

        col1, col2 = st.columns(2)

        col1.metric(
            "Total Records Read",
            f"{records_read:,}"
        )

        col2.metric(
            "Total Records Loaded",
            f"{records_loaded:,}"
        )

        # Display execution totals for each source.
        st.subheader("Pipeline Performance by Source")

        if not source_df.empty:
            st.dataframe(
                source_df,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No source execution records are available.")

        # Display the most recent audit records.
        st.subheader("Recent Execution History")

        if not history_df.empty:

            # Select only the main columns for the history table.
            display_columns = [
                "run_id",
                "source_name",
                "operation",
                "status",
                "records_read",
                "records_loaded",
                "started_at",
                "finished_at"
            ]

            st.dataframe(
                history_df[display_columns],
                use_container_width=True,
                hide_index=True
            )

            # Allow users to download the retrieved audit history.
            audit_csv = history_df.drop(
                columns=["details"],
                errors="ignore"
            ).to_csv(index=False).encode("utf-8")

            st.download_button(
                "Download Audit History (CSV)",
                data=audit_csv,
                file_name="etl_audit_history.csv",
                mime="text/csv"
            )

            # Allow inspection of an individual execution.
            with st.expander("View Individual Execution Details"):

                selected_run = st.selectbox(
                    "Select execution ID",
                    history_df["run_id"].tolist()
                )

                selected_record = history_df.loc[
                    history_df["run_id"] == selected_run
                ].iloc[0]

                st.json(
                    selected_record["details"]
                    if selected_record["details"] is not None
                    else {}
                )

        else:
            st.info("No execution history is available yet.")

        # Display the supplementary automated ETL log.
        st.subheader("Automated ETL Execution Log")

        if log_file.exists():

            # Read the latest log entries.
            log_lines = log_file.read_text(
                errors="replace"
            ).splitlines()

            with st.expander("View Automated ETL Log"):

                st.code(
                    "\n".join(log_lines[-100:]),
                    language="text"
                )

        else:
            st.info("The automated ETL log file is not available.")

    except Exception as error:

        # Display an application-level error without exposing credentials.
        st.error(
            f"Unable to retrieve ETL monitoring information: {error}"
        )

    finally:

        # Release database connection resources.
        if "engine" in locals():
            engine.dispose()


# Display the application footer.
st.divider()

st.caption("Local Data Integration Platform | Version 1.0")
