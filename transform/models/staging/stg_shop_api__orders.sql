-- One row per order *version* extracted from the API (the same order appears once per change).
select
    order_id,
    customer_id::integer       as customer_id,
    store_id::integer          as store_id,
    lower(channel)             as channel,
    lower(payment_method)      as payment_method,
    lower(status)              as status,
    placed_at,
    updated_at,
    _dlt_id                    as version_id,
    _dlt_load_id               as load_id,
    load_date
from {{ source('shop_api', 'orders') }}
