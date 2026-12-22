-- Share of raw rows where an optional column is empty.

{% set columns = [
    'age', 'bodyweight_kg', 'reported_weight_class', 'division', 'lifter_country',
    'meet_state', 'meet_town', 'total_kg'
] %}

{% for column in columns %}

select
    '{{ column }}' as column_name,
    count(*) as total_rows,
    count(*) - count({{ column }}) as missing_rows,
    (count(*) - count({{ column }})) / count(*) as missing_share

from {{ ref('stg_opl__results') }}

{% if not loop.last %}union all{% endif %}

{% endfor %}
