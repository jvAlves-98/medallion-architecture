# ADR-0002: Lakekeeper as Iceberg catalog, Silo as object storage

**Status:** Accepted
**Date:** 2026-12-17
**Deciders:** Project maintainer

## Context
Iceberg needs a catalog that tracks table metadata, and both Bronze files and Iceberg data
need S3-compatible storage. Engines should not hold long-lived storage keys.

## Decision
- **Lakekeeper** (Iceberg REST catalog, Apache-2.0, metadata in Postgres) with **vended
  credentials**: the engine authenticates to the catalog and receives short-lived STS
  credentials scoped to the table it touches.
- **Silo**, a maintained fork of MinIO, as the S3-compatible store (it keeps STS support,
  which vended credentials need).

## Options Considered

| Option | Pros | Cons |
|---|---|---|
| Lakekeeper (chosen) | REST standard, credential vending, single binary, Postgres-backed | younger project |
| Apache Polaris | REST standard, strong governance | heavier to run locally |
| Hadoop/JDBC catalog | simple | no credential vending, engine-specific |
| MinIO community image | well known | community edition no longer maintained as before |
| Silo (chosen) | MinIO-compatible API and tooling, maintained, STS | smaller community |

## Consequences
- Any Iceberg REST client (Spark, Trino, PyIceberg) can read Silver with the same catalog.
- DuckDB never sees the storage root keys for Silver; Bronze reads use a scoped secret.
- The catalog bootstrap is a one-shot container that is safe to re-run.
