# ADR-0005: SCD type 2 rebuilt from immutable Bronze, not dbt snapshots

**Status:** Accepted
**Date:** 2026-12-17
**Deciders:** Project maintainer

## Context
Customers and products change over time (city, segment, list price) and Gold needs their
history. dbt's built-in answer is `snapshot`, which compares the current source with the
previous snapshot on each run.

## Decision
Bronze keeps every observed version forever, so the history is **recomputed from Bronze on
every run** by a macro (`transform/macros/scd2.sql`): deduplicate versions, collapse versions
that changed no tracked attribute, and derive `[valid_from, valid_to)` windows with `lead()`.

## Options Considered
- **dbt snapshot:** standard, incremental. But it only sees the state at each run (two changes
  between runs collapse into one), cannot be backfilled, and a bug in it corrupts history
  permanently.
- **Rebuild from Bronze (chosen):** idempotent, sees every version that was ever extracted,
  and a logic fix repairs all of history. Costs a full scan of the entity's Bronze files.

## Consequences
- Backfills and late data land in the right window automatically.
- A singular test checks the windows are contiguous with exactly one current version per key.
- Revisit when an entity's Bronze history is too large to rescan each run: switch that model
  to an incremental merge of new versions.
