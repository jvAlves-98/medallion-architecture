#!/usr/bin/env bash
# Creates one database per platform component on first start of the Postgres container.
# A single Postgres instance keeps the local stack light; in production each would be separate.
set -euo pipefail

for db in airflow lakekeeper shop warehouse metabase; do
  echo "creating database: ${db}"
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<-SQL
    SELECT 'CREATE DATABASE ${db}'
    WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${db}')\gexec
SQL
done

# Read-only role for BI tools: it can read the Gold schema and nothing else. Default privileges
# make every table dbt (re)creates in gold readable without re-granting after each run.
echo "creating read-only role: ${BI_READER_USER}"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname warehouse \
  -v reader="$BI_READER_USER" -v reader_password="$BI_READER_PASSWORD" -v owner="$POSTGRES_USER" <<-'SQL'
    SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'reader', :'reader_password')
    WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'reader')\gexec
    CREATE SCHEMA IF NOT EXISTS gold AUTHORIZATION :"owner";
    GRANT CONNECT ON DATABASE warehouse TO :"reader";
    GRANT USAGE ON SCHEMA gold TO :"reader";
    GRANT SELECT ON ALL TABLES IN SCHEMA gold TO :"reader";
    ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA gold GRANT SELECT ON TABLES TO :"reader";
SQL
