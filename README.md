# Medallion Lakehouse

[![CI](https://github.com/jvAlves-98/medallion-architecture/actions/workflows/ci.yml/badge.svg)](https://github.com/jvAlves-98/medallion-architecture/actions/workflows/ci.yml)

A self-contained, open-source reference implementation of a **medallion lakehouse**,
orchestrated by Apache Airflow 3. It runs on a laptop with a single `docker compose up`, and
CI rebuilds the whole platform from scratch on every push.

![Sales overview dashboard, built on the Gold layer](docs/img/dashboard.png)

```mermaid
flowchart LR
    API[Shop API<br/>REST] -->|dlt| B[(Bronze<br/>object storage)]
    OLTP[(Shop OLTP<br/>Postgres)] -->|dlt| B
    B -->|dbt + DuckDB| S[(Silver<br/>Apache Iceberg)]
    S -->|dbt + DuckDB| G[(Gold<br/>Postgres)]
    G --> BI[Metabase<br/>dashboard]
    AF{{Airflow 3}} -.orchestrates.-> B & S & G
    LK[[Lakekeeper<br/>Iceberg REST catalog]] -.catalogs.-> S
```

| Layer | Stack | Purpose |
|---|---|---|
| Bronze | dlt → S3-compatible storage | raw, immutable files partitioned by load date |
| Silver | dbt-duckdb → Apache Iceberg (Lakekeeper REST catalog) | cleaned, typed, deduplicated, history-tracked |
| Gold | dbt-duckdb → Postgres | star schema (SCD2 dimensions, point-in-time facts) ready for BI |
| Consumption | Metabase | sales dashboard, provisioned as code |
| Orchestration | Apache Airflow 3.3 (LocalExecutor) | asset-driven scheduling across layers |

Design decisions and their trade-offs are recorded as [ADRs](docs/adr/README.md).

## Source systems

A fictional retail chain, generated deterministically (fixed seed), so every clone sees the
same history:

- **Shop API** (REST): orders with nested line items and a status lifecycle
  (`placed → paid → shipped → delivered`, or `cancelled`). `GET /orders` filters on
  `updated_since`/`updated_until` and paginates with a `next_url` that pins the snapshot time.
- **Shop OLTP** (Postgres): stores, products and customers. A simulator edits customers,
  reprices products and signs up new customers every few minutes, so the history keeps moving.

## Bronze ingestion

One Airflow DAG per source system (`bronze_shop_api`, `bronze_shop_db`), built from a single
template. Each run extracts with [dlt](https://dlthub.com), incrementally on `updated_at`, and
**appends** Parquet files. Nothing is ever rewritten:

```
s3://bronze/<env>/<source>/<table>/load_date=YYYY-MM-DD/<load_id>.<file_id>.parquet
```

- **Incremental by default:** dlt keeps the cursor in its state, stored next to the data.
- **Backfill:** trigger the DAG with `since` and `until` (ISO-8601). That window is extracted
  again without moving the cursor.
- **Explicit environment:** the `lakehouse_env` Variable (`local`/`dev`/`prod`) is required.
  A missing value fails the task instead of falling back to a default.
- **Guard rails:** DAGs are created paused, every task alerts on failure (a log line, plus a
  webhook if `alert_webhook_url` is set), and each source system has its own pool.

## Silver (Apache Iceberg)

The `silver_shop` DAG has no clock: it runs when either Bronze asset is updated. It checks
Bronze freshness, then runs a single `dbt build` (models and tests). dbt runs on
**DuckDB as an in-memory engine**: it reads Bronze Parquet straight from object storage and
writes **Iceberg** tables through the Lakekeeper REST catalog, so nothing is stored in DuckDB
itself.

| Table | Strategy | Notes |
|---|---|---|
| `orders` | incremental (delete+insert by `order_id`) | latest version of each order, amounts rolled up from its lines |
| `order_items` | incremental | the lines of each order's latest version |
| `order_status_history` | incremental | every status with time spent in it |
| `customers` | SCD type 2, rebuilt from Bronze | city/segment/e-mail changes open a new version |
| `products` | SCD type 2, rebuilt from Bronze | list-price history |
| `stores` | latest version | |

- **Incremental and backfill-safe:** each incremental model re-evaluates only the orders found
  in Bronze loads it has not processed yet. The winner is always the version with the latest
  `updated_at`, so a backfill (which is a new load of old data) never overwrites newer state.
- **SCD2 from immutable Bronze:** Bronze keeps every observed version, so the dimension history
  is recomputed on each run (`macros/scd2.sql`). That is idempotent, and a fix to the logic
  repairs all of history. Versions that change no tracked attribute are collapsed.
- **Cleaning:** amounts arrive as strings and become decimals, e-mails are trimmed and
  lower-cased (empty ones become `NULL`), and duplicate deliveries are removed.
- **Tests:** keys, accepted values and referential integrity, plus singular tests that SCD2
  windows are contiguous with exactly one current row, and that order totals match their lines.

## Gold (Postgres star schema)

The `gold_shop` DAG runs whenever Silver is rebuilt. The same dbt project reads the Silver
Iceberg tables and writes a star schema to Postgres, where BI tools expect it.

| Table | Grain |
|---|---|
| `fct_sales` | one order line |
| `fct_orders` | one order, with hours to deliver |
| `agg_daily_store_sales` | one store per day (what the dashboard reads) |
| `dim_customer`, `dim_product` | one version of a customer/product (SCD type 2) |
| `dim_store`, `dim_date` | one store / one calendar day |

- **Point-in-time joins:** facts point at the customer and product *versions* valid when the
  order was placed, so revenue by segment reflects the customer as they were at the time, and
  a sale keeps the list price of its day.
- **Unknown members:** every dimension has an `unknown` row, so a fact never loses a row to
  an inner join. A test fails if any sale actually lands on it.
- **Reconciliation:** a test checks that daily Gold revenue equals the sum of the Silver orders.
- **Least privilege:** the dashboard connects as `bi_reader`, a role that can only `SELECT`
  from the `gold` schema. Default privileges keep it working after dbt rebuilds the tables.
- **No passwords in DSNs:** dbt attaches Postgres through a DuckDB secret built from
  environment variables, so credentials never appear in connection strings or dbt logs.

### Dashboard

`metabase-init` provisions Metabase through its API on first start: the admin user, the Gold
database (as `bi_reader`) and a **Sales overview** dashboard: revenue, orders, average ticket,
cancellation rate, daily revenue, revenue by category, channel and customer segment, top stores,
plus delivery time by store. Re-running it leaves an existing dashboard untouched.

## Quickstart

```bash
docker compose up -d --build     # first run builds the Airflow image
docker compose ps                # every service should be healthy
```

| Service | URL |
|---|---|
| Airflow UI | http://localhost:8080 |
| Object storage console | http://localhost:9001 |
| Iceberg catalog (REST) | http://localhost:8181/catalog |
| Shop API (docs) | http://localhost:8000/docs |
| Metabase | http://localhost:3000 (`admin@example.com` / `Lakehouse-admin-1`) |

Ports and credentials have local defaults; override them in a `.env` file
(see [.env.example](.env.example)).

Run a DAG once without unpausing it:

```bash
docker compose exec airflow-scheduler airflow dags test bronze_shop_api
docker compose exec airflow-scheduler airflow dags test bronze_shop_api \
  -c '{"since": "2026-12-01T00:00:00Z", "until": "2026-12-02T00:00:00Z"}'   # backfill
docker compose exec airflow-scheduler airflow dags test silver_shop
docker compose exec airflow-scheduler airflow dags test gold_shop
```

Unpaused, the DAGs chain themselves: Bronze runs hourly, and each new Bronze load triggers
Silver, which triggers Gold, through Airflow assets.

## Tests and CI

```bash
# DAGs and shared code, on the stock Airflow image (no dlt/dbt: proves imports stay lazy)
docker run --rm -v "$PWD:/repo" -w /repo --entrypoint bash apache/airflow:3.3.0 \
  -c "pip install -q pytest && python -m pytest -q"

# Source systems
docker run --rm -v "$PWD/source_api:/srv" -w /srv python:3.12-slim \
  sh -c "pip install -q -r requirements-dev.txt && python -m pytest -q tests"

# Lint
ruff check . && ruff format --check .
```

[GitHub Actions](.github/workflows/ci.yml) runs lint and both test suites, then an
**end-to-end** job: it starts the whole stack from a clean checkout, runs Bronze → Silver →
Gold twice (a full load, then an incremental one; every dbt build runs its data tests), and
executes every dashboard card through the Metabase API.

## Repository layout

```
dags/            Airflow DAGs: common/ (shared helpers), shop/ (one module per layer)
transform/       dbt project: staging, silver (Iceberg) and gold (Postgres) models, tests, macros
source_api/      the fictional source systems (FastAPI + OLTP simulator) and their tests
infra/           Postgres bootstrap and Metabase provisioning
docker/airflow/  Airflow image (dlt, DuckDB, dbt in its own virtualenv)
docs/adr/        architecture decision records
tests/           DAG integrity and shared-code tests
```

## License

[MIT](LICENSE)
