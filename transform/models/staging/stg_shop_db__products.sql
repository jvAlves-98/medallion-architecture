select
    product_id::integer         as product_id,
    sku,
    trim(name)                  as product_name,
    category,
    unit_price::decimal(12, 2)  as list_price,
    updated_at,
    _dlt_load_id                as load_id
from {{ source('shop_db', 'products') }}
