{{ config(materialized="view") }}

-- One row per result and lift: the three lifts of a result become three rows.
-- Lifts with no recorded weight at all (no-shows, or lifts outside the event) are dropped.

{% for lift in ['squat', 'bench', 'deadlift'] %}

select
    result_id,
    '{{ lift }}' as lift,
    lifter_name,
    sex,
    bodyweight_kg,
    federation,
    meet_date,
    meet_country,
    meet_state,
    meet_town,
    meet_name,
    is_sanctioned,
    equipment,
    place,
    {{ lift }}_1_kg as attempt_1_kg,
    {{ lift }}_2_kg as attempt_2_kg,
    {{ lift }}_3_kg as attempt_3_kg,
    {{ lift }}_4_kg as attempt_4_kg,
    {{ lift }}_best_kg as best_kg,
    {{ lift }}_has_zero as has_zero_weight

from {{ ref('stg_opl__results') }}
where coalesce(
    {{ lift }}_1_kg, {{ lift }}_2_kg, {{ lift }}_3_kg, {{ lift }}_4_kg, {{ lift }}_best_kg
) is not null
    or {{ lift }}_has_zero

{% if not loop.last %}union all{% endif %}

{% endfor %}
