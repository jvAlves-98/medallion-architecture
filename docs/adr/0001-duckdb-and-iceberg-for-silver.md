# ADR-0001: DuckDB + Apache Iceberg for the Silver layer

**Status:** Accepted
**Date:** 2026-12-17
**Deciders:** Project maintainer

## Context
Silver must be an open table format (readable by any engine, with schema evolution, snapshots
and row-level updates), transformed with dbt, and the whole platform must run on a laptop with
one `docker compose up`. The data volume is tens of thousands of rows per day; a production
deployment of the same design would be a few orders of magnitude larger, not more.

## Decision
dbt runs on **DuckDB as an in-memory engine** (dbt-duckdb). It reads Bronze Parquet directly
from object storage and writes **Apache Iceberg** tables through an Iceberg REST catalog
(Lakekeeper). Nothing is persisted in DuckDB itself.

## Options Considered

### Option A: Spark + Iceberg (dbt-spark)
| Dimension | Assessment |
|---|---|
| Complexity | High: Spark master/worker or Thrift server, JVM tuning |
| Cost | ~4-6 GB RAM just for Spark on a laptop |
| Scalability | Excellent, horizontal |
| Familiarity | The industry default for Iceberg writes |

**Pros:** the most mature Iceberg writer, scales to any size.
**Cons:** heavy for a local stack; slow start-up dominates small runs.

### Option B: DuckDB + Iceberg (chosen)
| Dimension | Assessment |
|---|---|
| Complexity | Low: a Python library inside the Airflow task |
| Cost | Hundreds of MB of RAM, seconds per run |
| Scalability | Single node; fine up to tens of GB per run |
| Familiarity | Growing quickly; Iceberg writes are recent |

**Pros:** light and fast; the same SQL runs in CI; no cluster to operate.
**Cons:** Iceberg write support (DML, MERGE) in DuckDB is recent; single node.

### Option C: PyIceberg writes, DuckDB reads
**Pros:** mature Python writer. **Cons:** transformations would leave dbt and move into Python.

## Trade-off Analysis
The risk of Option B was write support. A spike (`scripts/spike_duckdb_iceberg.py`) validated
CREATE, INSERT, UPDATE, DELETE and MERGE through Lakekeeper before any model was written, with
Option C kept as the fallback. At this volume Spark's scalability buys nothing and costs most
of the laptop's memory.

## Consequences
- Easier: one process per run, fast CI, the same engine reads Bronze, Silver and writes Gold.
- Harder: no rename on Iceberg tables through DuckDB (see ADR-0004); a single run must fit
  one machine.
- Revisit when a single run no longer fits one node: the Iceberg tables stay readable by
  Spark/Trino, so only the engine would change, not the data.
