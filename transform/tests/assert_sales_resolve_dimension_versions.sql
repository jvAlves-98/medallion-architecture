-- Every sale must find the customer and product version that was valid when it was placed.
-- A hit on the 'unknown' member means a gap in the SCD2 validity windows.
select order_item_id, customer_sk, product_sk, store_sk
from {{ ref('fct_sales') }}
where 'unknown' in (customer_sk, product_sk, store_sk)
