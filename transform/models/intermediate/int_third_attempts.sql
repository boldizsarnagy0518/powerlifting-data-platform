-- One row per usable second-to-third attempt pair, with its jump and groups.

with pairs as (

    select
        result_id,
        lift,
        sex,
        bodyweight_kg,
        equipment,
        case when attempt_2_kg > 0 then 'made' else 'missed' end as second_attempt,
        abs(attempt_3_kg) - abs(attempt_2_kg) as jump_kg,
        attempt_3_kg > 0 as is_success

    from {{ ref('int_attempt_checks') }}
    where exclusion_reason is null

)

select
    pairs.result_id,
    pairs.lift,
    pairs.sex,
    -- No class when bodyweight is missing or sex is Mx. Such rows count only in "All" groups.
    coalesce(weight_classes.weight_class, 'Unknown') as weight_class,
    -- Unlimited and Straps are too rare to filter by. They count only in "All" groups.
    case
        when pairs.equipment in ('Raw', 'Wraps', 'Single-ply', 'Multi-ply') then pairs.equipment
        else 'Other'
    end as equipment,
    pairs.second_attempt,
    pairs.jump_kg,
    jump_bins.jump_bin,
    pairs.is_success

from pairs
left join {{ ref('weight_classes') }} as weight_classes
    on pairs.sex = weight_classes.sex
    and pairs.bodyweight_kg > weight_classes.over_kg
    and pairs.bodyweight_kg <= weight_classes.up_to_kg
left join {{ ref('jump_bins') }} as jump_bins
    on pairs.second_attempt = jump_bins.second_attempt
    and pairs.jump_kg > jump_bins.over_kg
    and pairs.jump_kg <= jump_bins.up_to_kg
