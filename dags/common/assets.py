"""Assets shared between DAGs: each layer announces what it produced, the next layer listens."""

from airflow.sdk import Asset

BRONZE_SHOP_API = Asset(name="bronze_shop_api", uri="s3://bronze/shop_api")
BRONZE_SHOP_DB = Asset(name="bronze_shop_db", uri="s3://bronze/shop_db")
SILVER_SHOP = Asset(name="silver_shop", uri="iceberg://lakehouse/silver")
# Postgres asset URIs must name host, database, schema and table: the aggregate the BI reads.
GOLD_SHOP = Asset(name="gold_shop", uri="postgres://postgres:5432/warehouse/gold/agg_daily_store_sales")
