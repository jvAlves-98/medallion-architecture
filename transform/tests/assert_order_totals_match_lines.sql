-- An order's amounts must equal the sum of its lines.
select o.order_id, o.net_amount, sum(i.net_amount) as lines_net_amount
from {{ ref('orders') }} o
join {{ ref('order_items') }} i using (order_id)
group by o.order_id, o.net_amount, o.gross_amount
having o.net_amount <> sum(i.net_amount) or o.gross_amount <> sum(i.gross_amount)
