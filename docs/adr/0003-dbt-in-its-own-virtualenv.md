# ADR-0003: dbt Core 1.x in its own virtualenv inside the Airflow image

**Status:** Accepted
**Date:** 2026-12-17
**Deciders:** Project maintainer

## Context
dbt and Airflow pin overlapping dependencies (protobuf, jinja, sqlparse, …). Installing them in
one environment makes every upgrade of either a dependency puzzle. dbt also has two lines:
dbt Core 1.x (Python, adapter ecosystem) and the newer v2 engine.

## Decision
The Airflow image installs **dbt-core 1.12 + dbt-duckdb in a separate virtualenv**
(`/home/airflow/dbt-venv`, exposed as `DBT_BIN`). Tasks call it as a subprocess
(`dags/common/dbt.py`), passing credentials from Airflow Connections as environment variables
that `profiles.yml` reads with `env_var()`.

## Options Considered
- **Same environment as Airflow:** simplest, but couples upgrades and breaks `pip check`.
- **Separate venv (chosen):** isolated, still one image and no extra service.
- **Container per dbt run (DockerOperator/KubernetesPodOperator):** best isolation, but needs a
  Docker socket or a cluster: too much for a local reference stack.
- **dbt v2 engine:** dbt-duckdb, the adapter this project relies on (attaching Iceberg and
  Postgres, per-attachment capabilities), is built for dbt Core 1.x.

## Consequences
- Airflow and dbt upgrade independently; `pip check` stays clean in both environments.
- dbt output streams into the task log; compiled files and logs go to a per-run temporary
  directory, so concurrent runs never share state.
- Revisit dbt v2 when a DuckDB adapter for it covers the same features.
