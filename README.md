# Nexorium DHIS2 ETL Integration Platform

A Dockerised, multi-source ETL integration platform built with Python, PostgreSQL and Streamlit.

The platform provides a practical foundation for extracting data from different sources, processing and validating records, storing integration data, and monitoring ETL activity through an executive dashboard.

## Key Features

- DHIS2 API connectivity and integration workflows.
- CSV and Excel data extraction.
- REST API and JSON data extraction.
- PostgreSQL, SQL Server and MySQL database connectors.
- Data validation, profiling and transformation.
- PostgreSQL storage for integration records and audit logs.
- Streamlit executive dashboard.
- Docker Compose deployment.

## Technology Stack

- Python 3.12
- PostgreSQL 16
- Streamlit
- SQLAlchemy
- Pandas
- Docker and Docker Compose
- DHIS2 Web API

## Architecture

Data sources -> Python connectors -> ETL processing -> PostgreSQL warehouse -> Streamlit dashboard

The application separates extraction, transformation, validation and loading activities into reusable components.

DHIS2 data imports should only be performed after the required mappings and destination identifiers have been verified.

## Requirements

Install the following before starting:

- Docker Desktop with WSL 2 integration, or Docker Engine with Docker Compose.
- Git (for cloning the repository).

## Installation with Docker

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-GITHUB-USERNAME/nexorium-dhis2-etl.git
cd nexorium-dhis2-etl
```

### 2. Create the environment configuration

```bash
# Copy the example configuration.
cp .env.docker.example .env.docker

# Open the configuration file for editing.
nano .env.docker
```

Replace the placeholder values with your own configuration.

Use a strong PostgreSQL password. Keep `.env.docker` private and never commit it to GitHub.

### 3. Build and start the application

```bash
# Build the application image and start the containers.
docker compose --env-file .env.docker up -d --build
```

### 4. Open the dashboard

Open the following address in your browser:

http://localhost:8503

### 5. Check container status

```bash
# Confirm that the application and database containers are running.
docker compose ps
```

### 6. Stop the application

```bash
# Stop the containers while preserving database and uploaded data volumes.
docker compose down
```

To permanently delete the Docker database and stored volumes, use `docker compose down -v`. This deletes the data stored in those volumes.

## Running ETL Workflows

The application includes command-line and dashboard workflows for supported data sources.

Example commands:

```bash
# Test the DHIS2 connection.
python main.py test-dhis2

# Run a DHIS2 dataset extraction.
python main.py run-dhis2 --dataset-id DATASET_ID --period 202501 --org-unit ORG_UNIT_ID

# Run a configured source.
python main.py run-source --source SOURCE_NAME
```

Replace the example identifiers with valid values from your environment.

Source settings are maintained in `config/sources.yaml`.

## Project Structure

```text
dhis2_integration/
├── app.py
├── app_executive.py
├── main.py
├── config/
├── connectors/
├── database/
├── etl/
├── scripts/
├── tests/
├── data/
├── logs/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── requirements-dev.txt
├── .env.example
└── .env.docker.example
```

## Data and Security

- Do not commit `.env`, `.env.docker`, passwords, API tokens or private connection strings.
- Use the example environment files as configuration templates.
- Do not upload real patient-level or confidential datasets.
- Review source mappings and destination identifiers before importing data into DHIS2.
- The Docker deployment uses its own PostgreSQL container and persistent Docker volumes.

## Development and Testing

Activate your Python environment and install dependencies:

```bash
# Activate the project virtual environment.
source ../.venv-bigdata/bin/activate

# Install application dependencies.
pip install -r requirements.txt

# Run the automated tests.
pytest -q
```

## Project Status

This project is an evolving ETL integration platform intended for demonstration, development and further extension.

Additional production deployment work, including authentication, access control, backup procedures and operational security hardening, should be completed before exposing the application to external users.

## License

A project licence has not yet been selected.
