# ADR-0007: LocalExecutor and a single Postgres instance

**Status:** Accepted
**Date:** 2026-12-17
**Deciders:** Project maintainer

## Context
The stack must start on a laptop. Airflow's official compose uses CeleryExecutor with Redis
and workers; each platform component also wants its own database.

## Decision
- Airflow runs with **LocalExecutor** (scheduler runs tasks as subprocesses).
- One **Postgres** instance hosts five databases: `airflow`, `lakekeeper`, `shop` (the source
  OLTP), `warehouse` (Gold) and `metabase`.
- Concurrency against shared resources is capped with **pools** (`shop_api`, `shop_db`,
  `lakehouse_compute`), not with executor sizing.

## Consequences
- Fewer services to run and monitor (no Redis, no Celery workers), and a smaller memory footprint.
- In production, the executor would be Celery or Kubernetes and each database would be its own
  managed instance; DAG code does not change, because nothing in it depends on the executor.
