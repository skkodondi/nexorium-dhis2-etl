# Use Python 3.12 as the application runtime.
FROM python:3.12-slim

# Configure Python runtime behaviour.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set the application working directory.
WORKDIR /app

# Install required system packages.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the ETL application.
COPY . .

# Create application directories.
RUN mkdir -p /app/data/incoming /app/logs

# Expose the Streamlit port.
EXPOSE 8501

# Start the executive dashboard.
CMD ["streamlit", "run", "app_executive.py", "--server.address=0.0.0.0", "--server.port=8501"]
