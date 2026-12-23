-- One row per result and lift, plus the reason why a row cannot be used.
-- exclusion_reason is null for a usable second-to-third attempt pair.

with lift_results as (

    select * from {{ ref('int_lift_results') }}

),

-- A lifter who enters two divisions is listed twice with the same lifts. Those lifts
-- happened once on the platform, so only the first line in the file counts.
first_listings as (

    select
        lift,
        min(result_id) as result_id
    from lift_results
    where attempt_2_kg is not null and attempt_3_kg is not null
    group by
        lifter_name, meet_date, federation, meet_country, meet_state, meet_town, meet_name,
        lift, attempt_1_kg, attempt_2_kg, attempt_3_kg

)

select
    lift_results.result_id,
    lift_results.lift,
    lift_results.sex,
    lift_results.bodyweight_kg,
    lift_results.equipment,
    lift_results.attempt_2_kg,
    lift_results.attempt_3_kg,
    -- The order matters: a row gets the first reason that fits.
    case
        when has_zero_weight
            then 'zero-weight attempt'
        when coalesce(attempt_1_kg, attempt_2_kg, attempt_3_kg) is null
            then 'attempts not reported'
        when attempt_2_kg is null or attempt_3_kg is null
            then 'second or third attempt missing'
        when place = 'DD'
            then 'doping disqualification'
        when not is_sanctioned
            then 'unsanctioned meet'
        when first_listings.result_id is null
            then 'same lifts listed twice'
        when abs(attempt_3_kg) < abs(attempt_2_kg)
            then 'third lighter than second'
        when attempt_2_kg > 0 and abs(attempt_3_kg) = attempt_2_kg
            then 'no increase after a made second'
    end as exclusion_reason

from lift_results
left join first_listings
    on lift_results.result_id = first_listings.result_id
    and lift_results.lift = first_listings.lift
