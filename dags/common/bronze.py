"""Bronze layer conventions: where raw files land and how they are laid out.

Bronze is immutable: dlt only ever appends new files, partitioned by load date, in the
format they came from the source. Nothing is rewritten; Silver deduplicates.

    s3://bronze/<env>/<source>/<table>/load_date=YYYY-MM-DD/<load_id>.<file_id>.parquet
"""

from __future__ import annotations

from datetime import datetime

BRONZE_BUCKET = "bronze"
OBJECT_STORE_CONN_ID = "object_store"
LAYOUT = "{table_name}/load_date={YYYY}-{MM}-{DD}/{load_id}.{file_id}.{ext}"


def bronze_url(env: str) -> str:
    return f"s3://{BRONZE_BUCKET}/{env}"


def s3_credentials(conn_id: str = OBJECT_STORE_CONN_ID) -> dict:
    from airflow.sdk import BaseHook

    conn = BaseHook.get_connection(conn_id)
    extra = conn.extra_dejson
    return {
        "aws_access_key_id": conn.login,
        "aws_secret_access_key": conn.password,
        "endpoint_url": extra["endpoint_url"],
        "region_name": extra.get("region_name", "us-east-1"),
    }


def bronze_destination(env: str, load_datetime: datetime):
    """dlt filesystem destination for Bronze; `load_datetime` drives the load_date partition."""
    import dlt
    import pendulum

    return dlt.destinations.filesystem(
        bucket_url=bronze_url(env),
        credentials=s3_credentials(),
        layout=LAYOUT,
        current_datetime=pendulum.instance(load_datetime),
    )


def run_bronze_pipeline(source_name: str, data, env: str, load_datetime: datetime) -> dict:
    """Run one dlt load into Bronze and return a small summary for the task log/XCom."""
    import dlt

    pipeline = dlt.pipeline(
        pipeline_name=f"bronze_{source_name}_{env}",
        destination=bronze_destination(env, load_datetime),
        dataset_name=source_name,
        progress="log",
    )
    info = pipeline.run(data, loader_file_format="parquet", write_disposition="append")
    info.raise_on_failed_jobs()
    rows = {
        table: count
        for table, count in pipeline.last_trace.last_normalize_info.row_counts.items()
        if not table.startswith("_dlt")
    }
    return {"load_ids": list(info.loads_ids), "rows": rows}
