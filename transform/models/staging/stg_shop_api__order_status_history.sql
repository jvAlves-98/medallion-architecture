select
    _dlt_parent_id  as version_id,
    lower(status)   as status,
    "at"            as changed_at
from {{ source('shop_api', 'orders__status_history') }}
