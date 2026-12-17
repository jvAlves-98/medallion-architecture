"""Run dbt (installed in its own virtualenv) from Airflow tasks.

Credentials are read from Airflow Connections/Variables at run time and handed to dbt as
environment variables, which profiles.yml reads with env_var(). Nothing is written to disk.
"""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile

log = logging.getLogger(__name__)

PROJECT_DIR = "/opt/airflow/transform"


def dbt_env() -> dict:
    from airflow.sdk import BaseHook, Variable

    from common.bronze import s3_credentials
    from common.env import lakehouse_env

    s3 = s3_credentials()
    warehouse = BaseHook.get_connection("warehouse_db")
    return {
        "LAKEHOUSE_ENV": lakehouse_env(),
        "S3_ACCESS_KEY": s3["aws_access_key_id"],
        "S3_SECRET_KEY": s3["aws_secret_access_key"],
        "S3_ENDPOINT": s3["endpoint_url"].split("://", 1)[-1],
        "S3_REGION": s3["region_name"],
        "ICEBERG_CATALOG_URI": Variable.get("iceberg_catalog_uri"),
        "ICEBERG_WAREHOUSE": Variable.get("iceberg_warehouse"),
        "WAREHOUSE_HOST": warehouse.host,
        "WAREHOUSE_PORT": str(warehouse.port or 5432),
        "WAREHOUSE_DB": warehouse.schema,
        "WAREHOUSE_USER": warehouse.login,
        "WAREHOUSE_PASSWORD": warehouse.password,
        "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
    }


def build_command(args: list[str], target_path: str) -> list[str]:
    dbt_bin = os.environ.get("DBT_BIN", "dbt")
    return [
        dbt_bin,
        *args,
        "--project-dir",
        PROJECT_DIR,
        "--profiles-dir",
        PROJECT_DIR,
        # per-run scratch dirs: concurrent runs never share compiled files or logs
        "--target-path",
        f"{target_path}/target",
        "--log-path",
        f"{target_path}/logs",
        # plain text: the output goes to the Airflow task log, not to a terminal
        "--no-use-colors",
    ]


def run_dbt(*args: str) -> None:
    """Run a dbt command, streaming its output to the task log; fail the task on error."""
    with tempfile.TemporaryDirectory(prefix="dbt-") as scratch:
        cmd = build_command(list(args), scratch)
        log.info("running: %s", " ".join(cmd))
        proc = subprocess.Popen(
            cmd,
            env={**os.environ, **dbt_env()},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        for line in proc.stdout:
            log.info(line.rstrip())
        if proc.wait() != 0:
            raise RuntimeError(f"dbt {' '.join(args)} failed with exit code {proc.returncode}")
