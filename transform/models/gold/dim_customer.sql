-- Customer dimension, SCD type 2: facts point at the version that was valid when the order was
-- placed, so revenue by segment or city reflects the customer as they were at the time.
select
    customer_sk,
    customer_id,
    customer_name,
    email,
    city,
    state,
    segment,
    version_number,
    valid_from,
    valid_to,
    is_current
from {{ ref('customers') }}

union all

-- unknown member: facts whose customer has no matching version still join
select
    'unknown', null, 'Unknown', null, null, null, null,
    null, null, null, null
