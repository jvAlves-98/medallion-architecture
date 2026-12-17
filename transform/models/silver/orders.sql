{{
  config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='order_id',
  )
}}

-- Current state of each order, with amounts rolled up from its lines.
with latest as (
    select *
    from {{ ref('int_order_versions') }}
    where order_id in ({{ changed_orders() }})
),

lines as (
    select
        version_id,
        count(*)                                                   as line_count,
        sum(quantity)                                              as item_quantity,
        sum(quantity * unit_price)                                 as gross_amount,
        sum(round(quantity * unit_price * discount_rate, 2))       as discount_amount
    from {{ ref('stg_shop_api__order_items') }}
    group by version_id
)

select
    o.order_id,
    o.customer_id,
    o.store_id,
    o.channel,
    o.payment_method,
    o.status,
    o.status = 'cancelled'                                       as is_cancelled,
    o.status = 'delivered'                                       as is_delivered,
    o.placed_at,
    o.placed_at::date                                            as order_date,
    o.updated_at,
    l.line_count,
    l.item_quantity,
    l.gross_amount::decimal(14, 2)                               as gross_amount,
    l.discount_amount::decimal(14, 2)                            as discount_amount,
    (l.gross_amount - l.discount_amount)::decimal(14, 2)         as net_amount,
    o.load_id                                                    as source_load_id
from latest o
join lines l using (version_id)
