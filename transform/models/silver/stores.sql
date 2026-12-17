-- Stores change rarely and nothing downstream needs their history: keep the latest version.
select store_id, store_name, city, state, opened_at, updated_at
from {{ ref('stg_shop_db__stores') }}
qualify row_number() over (partition by store_id order by updated_at desc, load_id desc) = 1
