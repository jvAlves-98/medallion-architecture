"""Gold: Silver Iceberg tables → dimensional model in Postgres, via dbt on DuckDB.

Runs whenever Silver is rebuilt (asset-driven). Builds the star schema (dimensions with SCD type 2
history, facts keyed point-in-time) and the daily aggregate the dashboard reads, then tests them,
including a reconciliation of Gold revenue against Silver.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.sdk import dag, task

from common.alerts import notify_failure
from common.assets import GOLD_SHOP, SILVER_SHOP


@dag(
    dag_id="gold_shop",
    description="Build and test the Gold star schema in Postgres with dbt.",
    schedule=[SILVER_SHOP],
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=True,
    tags=["gold", "dbt", "postgres"],
    default_args={
        "owner": "data-platform",
        "retries": 1,
        "retry_delay": timedelta(minutes=2),
        "on_failure_callback": notify_failure,
    },
    doc_md=__doc__,
)
def gold_shop():
    @task(pool="lakehouse_compute", outlets=[GOLD_SHOP], execution_timeout=timedelta(minutes=30))
    def build_gold() -> None:
        from common.dbt import run_dbt

        run_dbt("build", "--select", "path:models/gold")

    build_gold()


gold_shop()
