"""Smoke test: DuckDB writes and reads an Iceberg table through the Lakekeeper REST catalog.

Run inside the compose network:
    docker run --rm --network medallion-architecture_default -v "$PWD/scripts:/scripts" \
        python:3.12-slim sh -c "pip install -q duckdb && python /scripts/spike_duckdb_iceberg.py"
"""

import os

import duckdb

CATALOG_URI = os.environ.get("ICEBERG_CATALOG_URI", "http://lakekeeper:8181/catalog")
WAREHOUSE = os.environ.get("ICEBERG_WAREHOUSE", "lakehouse")

con = duckdb.connect()
print("duckdb", duckdb.__version__)
for ext in ("httpfs", "iceberg"):
    con.install_extension(ext)
    con.load_extension(ext)

con.execute(f"ATTACH '{WAREHOUSE}' AS lake (TYPE iceberg, URI '{CATALOG_URI}', AUTHORIZATION_TYPE 'none')")
con.execute("CREATE SCHEMA IF NOT EXISTS lake.spike")
con.execute("DROP TABLE IF EXISTS lake.spike.events")
con.execute(
    "CREATE TABLE lake.spike.events AS SELECT range AS id, 'event_' || range AS name, now() AS loaded_at FROM range(5)"
)
con.execute("INSERT INTO lake.spike.events SELECT 99, 'late', now()")
con.execute("UPDATE lake.spike.events SET name = 'updated' WHERE id = 1")
con.execute("DELETE FROM lake.spike.events WHERE id = 2")
con.execute(
    "MERGE INTO lake.spike.events t USING (SELECT 3 AS id, 'merged' AS name) s ON t.id = s.id "
    "WHEN MATCHED THEN UPDATE SET name = s.name "
    "WHEN NOT MATCHED THEN INSERT (id, name, loaded_at) VALUES (s.id, s.name, now())"
)
print(con.sql("SELECT id, name FROM lake.spike.events ORDER BY id").fetchall())
con.execute("DROP TABLE lake.spike.events")
con.execute("DROP SCHEMA lake.spike")
print("OK: create / insert / update / delete / merge via REST catalog")
