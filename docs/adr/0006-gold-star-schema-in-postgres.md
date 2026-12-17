# ADR-0006: Gold as a star schema in Postgres, rebuilt on each run

**Status:** Accepted
**Date:** 2026-12-17
**Deciders:** Project maintainer

## Context
Gold is read by BI tools and analysts, who expect a SQL database with low-latency queries and
a dimensional model. History-aware dimensions (ADR-0005) are only useful if facts join to the
right version.

## Decision
- The same dbt project writes Gold to **Postgres** through DuckDB's Postgres attachment.
  Credentials come from a DuckDB secret, so no password appears in a connection string.
- **Star schema:** facts (`fct_sales`, `fct_orders`) resolve dimension keys **point-in-time**
  (the version valid when the order was placed); every dimension has an `unknown` member.
- **Full rebuild** of every Gold table on each run; Postgres supports rename, so dbt swaps the
  new table in.
- BI connects as `bi_reader`, which can only `SELECT` from `gold`.

## Options Considered
- **Query Silver directly from BI (via Trino/DuckDB):** one copy less, but adds a query engine
  to operate and BI tools connect more easily to Postgres.
- **Incremental Gold:** cheaper per run, but every fact depends on SCD2 windows that can change
  retroactively (late data, backfills), which makes incremental logic error-prone. At this
  volume a rebuild takes about a second.

## Consequences
- Gold is always consistent with Silver; a reconciliation test checks revenue per day.
- Revisit incremental facts when a rebuild exceeds the freshness target.
