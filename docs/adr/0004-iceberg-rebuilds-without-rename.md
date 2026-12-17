# ADR-0004: Full rebuilds of Iceberg tables use drop + create (no rename)

**Status:** Accepted
**Date:** 2026-12-17
**Deciders:** Project maintainer

## Context
dbt's `table` materialization builds a temporary table and swaps it in with `ALTER TABLE …
RENAME`. Renaming Iceberg tables through DuckDB's Iceberg catalog integration is not supported,
nor are cascading drops or multi-statement transactions.

## Decision
The `lake` attachment declares `supports_rename: false`, `supports_drop_cascade: false` and
`supports_transactions: false` (`transform/profiles.yml`). dbt-duckdb then rebuilds a table
with **drop + create**. Large, append-heavy models are **incremental (delete+insert)** instead,
so only the SCD2 dimensions and `stores` are rebuilt.

## Consequences
- A full rebuild is **not atomic**: between the drop and the create, readers see no table.
  Acceptable here (one writer, rebuilds take seconds, BI reads Gold, not Silver).
- Every Iceberg write is still a snapshot, so the previous state of incremental tables stays
  available through time travel.
- Revisit if readers query Silver directly during runs: replace the rebuild with
  `CREATE OR REPLACE` on an engine that commits it atomically, or with an incremental MERGE.
