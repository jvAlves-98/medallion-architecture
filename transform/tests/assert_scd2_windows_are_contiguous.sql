-- SCD2 integrity for every history-tracked dimension: one current row per key, and each
-- version ends exactly where the next one begins (no gaps, no overlaps).
{% for model, key in [('customers', 'customer_id'), ('products', 'product_id')] %}
select '{{ model }}' as model, {{ key }}::varchar as entity_key, 'current rows <> 1' as problem
from {{ ref(model) }}
group by {{ key }}
having count(*) filter (where is_current) <> 1

union all

select '{{ model }}', {{ key }}::varchar, 'gap or overlap'
from (
    select {{ key }}, valid_to, lead(valid_from) over (partition by {{ key }} order by valid_from) as next_from
    from {{ ref(model) }}
)
where next_from is not null and next_from <> valid_to
{{ 'union all' if not loop.last }}
{% endfor %}
