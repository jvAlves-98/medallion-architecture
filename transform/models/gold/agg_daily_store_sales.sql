-- Daily sales per store, the grain the dashboard reads. Cancelled orders count as orders but
-- not as revenue.
select
    o.date_key,
    o.store_sk,
    count(*)::integer                                                  as orders,
    count(*) filter (where o.is_cancelled)::integer                    as cancelled_orders,
    coalesce(sum(o.item_quantity) filter (where not o.is_cancelled), 0)::integer as items_sold,
    coalesce(sum(o.net_amount) filter (where not o.is_cancelled), 0)::decimal(14, 2) as net_revenue,
    round(
        coalesce(sum(o.net_amount) filter (where not o.is_cancelled), 0)
        / nullif(count(*) filter (where not o.is_cancelled), 0), 2
    )::decimal(14, 2)                                                  as avg_ticket
from {{ ref('fct_orders') }} o
group by o.date_key, o.store_sk
