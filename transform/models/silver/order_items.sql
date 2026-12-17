{{
  config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='order_id',
  )
}}

-- Lines of each order's latest version (an order's lines are replaced as a whole).
select
    o.order_id || '-' || lpad(i.line_number::varchar, 3, '0')          as order_item_id,
    o.order_id,
    i.line_number,
    i.product_id,
    i.quantity,
    i.unit_price,
    i.discount_rate,
    (i.quantity * i.unit_price)::decimal(14, 2)                        as gross_amount,
    round(i.quantity * i.unit_price * i.discount_rate, 2)::decimal(14, 2) as discount_amount,
    (i.quantity * i.unit_price
        - round(i.quantity * i.unit_price * i.discount_rate, 2))::decimal(14, 2) as net_amount,
    o.load_id                                                          as source_load_id
from {{ ref('int_order_versions') }} o
join {{ ref('stg_shop_api__order_items') }} i using (version_id)
where o.order_id in ({{ changed_orders() }})
