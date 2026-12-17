-- One row per order line. Dimension keys are resolved point-in-time: the customer and product
-- versions that were valid when the order was placed (not the current ones).
select
    i.order_item_id,
    o.order_id,
    i.line_number,
    (year(o.order_date) * 10000 + month(o.order_date) * 100 + day(o.order_date))::integer as date_key,
    coalesce(c.customer_sk, 'unknown')                       as customer_sk,
    coalesce(p.product_sk, 'unknown')                        as product_sk,
    coalesce(o.store_id::varchar, 'unknown')                 as store_sk,
    o.channel,
    o.payment_method,
    o.status                                                 as order_status,
    o.is_cancelled,
    o.placed_at,
    i.quantity::integer                                      as quantity,
    i.unit_price,
    p.list_price                                             as list_price_at_sale,
    i.discount_rate,
    i.gross_amount,
    i.discount_amount,
    i.net_amount
from {{ ref('order_items') }} i
join {{ ref('orders') }} o using (order_id)
left join {{ ref('customers') }} c
    on c.customer_id = o.customer_id
   and o.placed_at >= c.valid_from and o.placed_at < c.valid_to
left join {{ ref('products') }} p
    on p.product_id = i.product_id
   and o.placed_at >= p.valid_from and o.placed_at < p.valid_to
