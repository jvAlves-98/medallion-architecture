-- Customer history (SCD type 2): one row per version, valid in [valid_from, valid_to).
{{ scd2(
    relation=ref('stg_shop_db__customers'),
    key='customer_id',
    attributes=['customer_name', 'email', 'city', 'state', 'segment'],
    first_valid_from='created_at',
) }}
