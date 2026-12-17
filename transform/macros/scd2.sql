{#
  Type-2 slowly changing dimension rebuilt from the immutable Bronze history.

  Every Bronze row is one observed version of an entity. Versions are deduplicated (the same
  version can land twice, e.g. after a backfill), versions that changed no tracked attribute are
  collapsed, and each surviving version gets a validity window [valid_from, valid_to).

  Because Bronze keeps every version forever, the whole dimension is recomputed on each run:
  idempotent, and a fix in this logic repairs all history at once.

  - relation:      staging model with one row per observed version
  - key:           business key column
  - attributes:    tracked columns (a change in any of them opens a new version)
  - first_valid_from: expression for the first version's start (e.g. the entity's created_at)
#}
{% macro scd2(relation, key, attributes, first_valid_from='updated_at') %}
with versions as (
    select
        *,
        md5(concat_ws('||', {% for a in attributes %}coalesce({{ a }}::varchar, '<null>'){{ ',' if not loop.last }}{% endfor %})) as row_hash
    from {{ relation }}
    qualify row_number() over (partition by {{ key }}, updated_at order by load_id desc) = 1
),

changes as (
    select *
    from versions
    qualify coalesce(lag(row_hash) over (partition by {{ key }} order by updated_at), '') <> row_hash
),

windowed as (
    select
        *,
        row_number() over (partition by {{ key }} order by updated_at) as version_number,
        lead(updated_at) over (partition by {{ key }} order by updated_at) as next_change_at
    from changes
)

select
    md5({{ key }}::varchar || '|' || updated_at::varchar) as {{ key | replace('_id', '') }}_sk,
    {{ key }},
    {% for a in attributes %}{{ a }},
    {% endfor -%}
    version_number,
    case when version_number = 1 then least({{ first_valid_from }}, updated_at) else updated_at end as valid_from,
    coalesce(next_change_at, timestamptz '9999-12-31 00:00:00+00') as valid_to,
    next_change_at is null as is_current,
    row_hash
from windowed
{% endmacro %}
