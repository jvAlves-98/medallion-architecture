-- Calendar covering every day with orders; date_key (yyyymmdd) is the join key used by facts.
with bounds as (
    select min(order_date) as first_day, max(order_date) as last_day
    from {{ ref('orders') }}
)

select
    (year(d) * 10000 + month(d) * 100 + day(d))::integer as date_key,
    d::date                                             as date_day,
    year(d)::integer                                    as year,
    quarter(d)::integer                                 as quarter,
    month(d)::integer                                   as month,
    monthname(d)                                        as month_name,
    weekofyear(d)::integer                              as iso_week,
    isodow(d)::integer                                  as day_of_week,
    dayname(d)                                          as day_name,
    isodow(d) in (6, 7)                                 as is_weekend
from bounds, generate_series(first_day, last_day, interval 1 day) as days(d)
