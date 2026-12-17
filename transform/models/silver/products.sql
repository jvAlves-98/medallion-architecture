-- Product history (SCD type 2): list-price changes open a new version.
{{ scd2(
    relation=ref('stg_shop_db__products'),
    key='product_id',
    attributes=['sku', 'product_name', 'category', 'list_price'],
    first_valid_from="timestamptz '2000-01-01 00:00:00+00'",
) }}
