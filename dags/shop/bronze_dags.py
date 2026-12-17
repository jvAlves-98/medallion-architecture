"""Bronze ingestion for the shop: one DAG per source system, built from the same template.

- bronze_shop_api: orders from the REST API (nested items and status history).
- bronze_shop_db:  stores, products and customers from the OLTP Postgres database.

Each run appends what changed since the last cursor. To backfill, trigger the DAG with both
`since` and `until` (ISO-8601): that window is re-extracted without moving the cursor.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.sdk import Asset, Param, dag, get_current_context, task

from common.alerts import notify_failure
from common.assets import BRONZE_SHOP_API, BRONZE_SHOP_DB


def _window():
    from shop.sources import Window

    params = get_current_context()["params"]
    return Window(since=params.get("since") or None, until=params.get("until") or None).validate()


def _load_datetime() -> datetime:
    return get_current_context()["dag_run"].run_after


def _extract_shop_api() -> dict:
    from airflow.sdk import BaseHook

    from common.bronze import run_bronze_pipeline
    from common.env import lakehouse_env
    from shop.sources import shop_api_source

    base_url = BaseHook.get_connection("shop_api").host
    source = shop_api_source(base_url, _window())
    return run_bronze_pipeline("shop_api", source, lakehouse_env(), _load_datetime())


def _extract_shop_db() -> dict:
    from airflow.sdk import BaseHook

    from common.bronze import run_bronze_pipeline
    from common.env import lakehouse_env
    from shop.sources import shop_db_source

    conn = BaseHook.get_connection("shop_db")
    url = f"postgresql+psycopg2://{conn.login}:{conn.password}@{conn.host}:{conn.port}/{conn.schema}"
    source = shop_db_source(url, _window())
    return run_bronze_pipeline("shop_db", source, lakehouse_env(), _load_datetime())


BRONZE_SOURCES = {
    "shop_api": {"extract": _extract_shop_api, "asset": BRONZE_SHOP_API, "pool": "shop_api"},
    "shop_db": {"extract": _extract_shop_db, "asset": BRONZE_SHOP_DB, "pool": "shop_db"},
}


def build_bronze_dag(source: str, extract, asset: Asset, pool: str):
    @dag(
        dag_id=f"bronze_{source}",
        description=f"Extract {source} with dlt and append it to Bronze (immutable).",
        schedule="@hourly",
        start_date=datetime(2026, 1, 1),
        catchup=False,
        max_active_runs=1,
        is_paused_upon_creation=True,
        tags=["bronze", "dlt", source],
        params={
            "since": Param(None, type=["null", "string"], description="backfill start, ISO-8601 (inclusive)"),
            "until": Param(None, type=["null", "string"], description="backfill end, ISO-8601 (exclusive)"),
        },
        default_args={
            "owner": "data-platform",
            "retries": 2,
            "retry_delay": timedelta(minutes=2),
            "on_failure_callback": notify_failure,
        },
        doc_md=__doc__,
    )
    def bronze():
        @task(task_id="extract_load", pool=pool, outlets=[asset], execution_timeout=timedelta(minutes=30))
        def extract_load() -> dict:
            return extract()

        extract_load()

    return bronze()


for _source, _cfg in BRONZE_SOURCES.items():
    globals()[f"bronze_{_source}"] = build_bronze_dag(_source, **_cfg)
