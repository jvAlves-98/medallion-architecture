-- The latest known version of each order, across all of Bronze.
-- Ties on updated_at (the same version loaded twice) go to the newest load.
select *
from {{ ref('stg_shop_api__orders') }}
qualify row_number() over (partition by order_id order by updated_at desc, load_id desc) = 1
