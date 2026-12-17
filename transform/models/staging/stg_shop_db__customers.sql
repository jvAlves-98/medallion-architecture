select
    customer_id::integer                    as customer_id,
    trim(name)                              as customer_name,
    -- the source has padded, upper-case and empty e-mails
    nullif(lower(trim(email)), '')          as email,
    trim(city)                              as city,
    upper(trim(state))                      as state,
    lower(segment)                          as segment,
    created_at,
    updated_at,
    _dlt_load_id                            as load_id
from {{ source('shop_db', 'customers') }}
