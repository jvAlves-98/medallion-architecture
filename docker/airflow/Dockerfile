ARG AIRFLOW_VERSION=3.3.0
FROM apache/airflow:${AIRFLOW_VERSION}

# Extraction libraries live in Airflow's environment (imported lazily inside tasks).
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# dbt gets its own virtualenv so its pins never fight Airflow's constraints.
ARG DBT_DUCKDB_VERSION=1.12.0
RUN python -m venv /home/airflow/dbt-venv \
 && /home/airflow/dbt-venv/bin/pip install --no-cache-dir "dbt-duckdb==${DBT_DUCKDB_VERSION}" "duckdb==2.0.1"
ENV DBT_BIN=/home/airflow/dbt-venv/bin/dbt

# Pre-install DuckDB extensions so runs work offline and start fast (shared by both venvs).
RUN python -c "import duckdb; c = duckdb.connect(); [c.install_extension(e) for e in ('httpfs', 'iceberg', 'avro', 'postgres')]"
