"""Silver: Bronze files → Apache Iceberg tables, via dbt on DuckDB.

Runs whenever either Bronze source lands new data (asset-driven, no clock). Checks the
freshness of Bronze, then builds and tests the staging and Silver models in one `dbt build`.
A failed test stops downstream layers from consuming bad data.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.sdk import dag, task

from common.alerts import notify_failure
from common.assets import BRONZE_SHOP_API, BRONZE_SHOP_DB, SILVER_SHOP


@dag(
    dag_id="silver_shop",
    description="Build and test the Silver Iceberg tables with dbt.",
    schedule=(BRONZE_SHOP_API | BRONZE_SHOP_DB),
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=True,
    tags=["silver", "dbt", "iceberg"],
    default_args={
        "owner": "data-platform",
        "retries": 1,
        "retry_delay": timedelta(minutes=2),
        "on_failure_callback": notify_failure,
    },
    doc_md=__doc__,
)
def silver_shop():
    @task(pool="lakehouse_compute")
    def source_freshness() -> None:
        from common.dbt import run_dbt

        run_dbt("source", "freshness")

    @task(pool="lakehouse_compute", outlets=[SILVER_SHOP], execution_timeout=timedelta(minutes=30))
    def build_silver() -> None:
        from common.dbt import run_dbt

        run_dbt("build", "--select", "path:models/staging", "path:models/silver")

    source_freshness() >> build_silver()


silver_shop()
