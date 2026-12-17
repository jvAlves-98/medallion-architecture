{#
  Order ids touched by Bronze loads this model has not processed yet.

  On a full refresh, every order. Incrementally, the orders in loads newer than the newest load
  already in {{ this }}. A backfill also produces a new load, so its orders get re-evaluated,
  and int_order_versions still picks the latest version, so old data never overwrites new.
#}
{% macro changed_orders() %}
    select distinct order_id
    from {{ ref('stg_shop_api__orders') }}
    {% if is_incremental() %}
    where load_id > (select coalesce(max(source_load_id), '') from {{ this }})
    {% endif %}
{% endmacro %}
