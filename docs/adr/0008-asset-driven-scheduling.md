# ADR-0008: Asset-driven scheduling between layers

**Status:** Accepted
**Date:** 2026-12-17
**Deciders:** Project maintainer

## Context
Each layer must run after the one before it has new data. Time-based schedules with offsets
("Silver at :15") break when an upstream run is slow or retried; a single DAG for all layers
couples sources that fail independently.

## Decision
Only Bronze runs on a clock (hourly, one DAG per source system). Each layer declares the
**Airflow asset** it produces (`outlets`) and the next layer is scheduled on it:
`silver_shop` runs when **either** Bronze asset updates (`BRONZE_SHOP_API | BRONZE_SHOP_DB`),
`gold_shop` runs when Silver updates.

## Consequences
- A slow or retried Bronze run simply delays Silver; nothing runs on stale data.
- A failed dbt test stops the chain: the asset is not emitted, so Gold keeps the last good data.
- All dbt runs share the `lakehouse_compute` pool (one slot), so two Silver runs never write
  the same Iceberg tables at once.
- The lineage between DAGs is visible in Airflow's asset graph.
