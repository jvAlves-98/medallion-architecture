-- agg_daily_store_sales has exactly one row per (day, store).
select date_key, store_sk, count(*) as rows
from {{ ref('agg_daily_store_sales') }}
group by date_key, store_sk
having count(*) > 1
