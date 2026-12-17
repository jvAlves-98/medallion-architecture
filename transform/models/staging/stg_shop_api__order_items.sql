-- Amounts arrive as strings from the API: cast to exact decimals here, once.
select
    _dlt_parent_id                          as version_id,
    line_number::integer                    as line_number,
    product_id::integer                     as product_id,
    quantity::integer                       as quantity,
    unit_price::decimal(12, 2)              as unit_price,
    coalesce(discount_rate, '0')::decimal(5, 4) as discount_rate
from {{ source('shop_api', 'orders__items') }}
