-- One row per result and lift, plus the reason why a row cannot be used.
-- exclusion_reason is null for a usable second-to-third attempt pair.

with checked as (

    select
        *,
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
            when abs(attempt_3_kg) < abs(attempt_2_kg)
                then 'third lighter than second'
            when attempt_2_kg > 0 and abs(attempt_3_kg) = attempt_2_kg
                then 'no increase after a made second'
        end as exclusion_reason
    from {{ ref('int_lift_results') }}

),

-- A lifter who enters two divisions is listed twice with the same lifts. Those lifts
-- happened once on the platform, so only one listing counts. It is chosen by what it says and
-- never by its place in the file: least supportive equipment first, then lowest bodyweight.
-- result_id only decides between listings that are the same in every column used later.
counted_listings as (

    select
        lift,
        result_id
    from checked
    where exclusion_reason is null
    qualify row_number() over (
        partition by
            lifter_name, meet_date, federation, meet_country, meet_state, meet_town, meet_name,
            lift, attempt_1_kg, attempt_2_kg, attempt_3_kg
        order by
            list_position(['Raw', 'Wraps', 'Single-ply', 'Multi-ply'], equipment) nulls last,
            equipment, bodyweight_kg nulls last, sex, result_id
    ) = 1

)

select
    checked.result_id,
    checked.lift,
    checked.sex,
    checked.bodyweight_kg,
    checked.equipment,
    checked.attempt_2_kg,
    checked.attempt_3_kg,
    case
        when checked.exclusion_reason is null and counted_listings.result_id is null
            then 'same lifts listed twice'
        else checked.exclusion_reason
    end as exclusion_reason

from checked
left join counted_listings
    on checked.result_id = counted_listings.result_id
    and checked.lift = counted_listings.lift
