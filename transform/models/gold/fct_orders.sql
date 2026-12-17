-- One row per order: amounts, outcome and fulfilment time.
with delivered as (
    select order_id, min(changed_at) as delivered_at
    from {{ ref('order_status_history') }}
    where status = 'delivered'
    group by order_id
)

select
    o.order_id,
    (year(o.order_date) * 10000 + month(o.order_date) * 100 + day(o.order_date))::integer as date_key,
    coalesce(c.customer_sk, 'unknown')                       as customer_sk,
    coalesce(o.store_id::varchar, 'unknown')                 as store_sk,
    o.channel,
    o.payment_method,
    o.status                                                 as order_status,
    o.is_cancelled,
    o.is_delivered,
    o.placed_at,
    d.delivered_at,
    round(date_diff('minute', o.placed_at, d.delivered_at) / 60.0, 1)::decimal(8, 1) as hours_to_deliver,
    o.line_count::integer                                    as line_count,
    o.item_quantity::integer                                 as item_quantity,
    o.gross_amount,
    o.discount_amount,
    o.net_amount
from {{ ref('orders') }} o
left join delivered d using (order_id)
left join {{ ref('customers') }} c
    on c.customer_id = o.customer_id
   and o.placed_at >= c.valid_from and o.placed_at < c.valid_to
