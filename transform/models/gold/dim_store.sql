-- Store dimension (type 1: only the current attributes matter for reporting).
select
    store_id::varchar as store_sk,
    store_id,
    store_name,
    city,
    state,
    opened_at
from {{ ref('stores') }}

union all

select 'unknown', null, 'Unknown', null, null, null
