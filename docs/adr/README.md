# Architecture decision records

| ADR | Decision |
|---|---|
| [0001](0001-duckdb-and-iceberg-for-silver.md) | DuckDB + Apache Iceberg for Silver, instead of Spark |
| [0002](0002-lakekeeper-and-silo.md) | Lakekeeper REST catalog with vended credentials; Silo object storage |
| [0003](0003-dbt-in-its-own-virtualenv.md) | dbt Core 1.x in its own virtualenv inside the Airflow image |
| [0004](0004-iceberg-rebuilds-without-rename.md) | Iceberg full rebuilds use drop + create (no rename) |
| [0005](0005-scd2-rebuilt-from-bronze.md) | SCD2 rebuilt from immutable Bronze, not dbt snapshots |
| [0006](0006-gold-star-schema-in-postgres.md) | Gold as a point-in-time star schema in Postgres |
| [0007](0007-local-executor-single-postgres.md) | LocalExecutor and a single Postgres instance |
| [0008](0008-asset-driven-scheduling.md) | Asset-driven scheduling between layers |
