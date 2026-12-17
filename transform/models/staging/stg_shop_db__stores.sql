select
    store_id::integer   as store_id,
    trim(name)          as store_name,
    trim(city)          as city,
    upper(trim(state))  as state,
    opened_at,
    updated_at,
    _dlt_load_id        as load_id
from {{ source('shop_db', 'stores') }}
