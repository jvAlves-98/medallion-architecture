{{
  config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='order_id',
  )
}}

-- Every status an order went through, with how long it stayed there.
-- The latest version carries the full history, so it alone is enough.
select
    o.order_id,
    h.status,
    h.changed_at,
    lead(h.changed_at) over (partition by o.order_id order by h.changed_at)   as left_at,
    date_diff(
        'minute', h.changed_at,
        lead(h.changed_at) over (partition by o.order_id order by h.changed_at)
    )                                                                         as minutes_in_status,
    o.load_id                                                                 as source_load_id
from {{ ref('int_order_versions') }} o
join {{ ref('stg_shop_api__order_status_history') }} h using (version_id)
where o.order_id in ({{ changed_orders() }})
