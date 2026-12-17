-- Product dimension, SCD type 2 (a list-price change opens a new version).
select
    product_sk,
    product_id,
    sku,
    product_name,
    category,
    list_price,
    version_number,
    valid_from,
    valid_to,
    is_current
from {{ ref('products') }}

union all

select
    'unknown', null, null, 'Unknown', 'Unknown', null,
    null, null, null, null
