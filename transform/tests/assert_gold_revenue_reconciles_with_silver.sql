-- Gold must not lose or invent money: net revenue per day in the aggregate equals the sum of the
-- non-cancelled Silver orders. Returns the days that disagree.
with gold as (
    select d.date_day, sum(a.net_revenue) as revenue
    from {{ ref('agg_daily_store_sales') }} a
    join {{ ref('dim_date') }} d using (date_key)
    group by d.date_day
),

silver as (
    select order_date as date_day, sum(net_amount) as revenue
    from {{ ref('orders') }}
    where not is_cancelled
    group by order_date
)

select *
from silver
full join gold using (date_day)
where coalesce(silver.revenue, 0) <> coalesce(gold.revenue, 0)
