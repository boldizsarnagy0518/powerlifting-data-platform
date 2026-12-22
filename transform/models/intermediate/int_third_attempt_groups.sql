-- One row per group and jump size, before small groups are hidden.
-- "All" rows are needed because the page cannot add up groups that were hidden.

with counted as (

    select
        lift,
        second_attempt,
        jump_bin,
        case when grouping(sex) = 1 then 'All' else sex end as sex,
        case when grouping(weight_class) = 1 then 'All' else weight_class end as weight_class,
        case when grouping(equipment) = 1 then 'All' else equipment end as equipment,
        count(*) as attempts,
        count(*) filter (where is_success) as successes

    from {{ ref('int_third_attempts') }}
    group by
        lift,
        second_attempt,
        jump_bin,
        -- Weight classes differ by sex, so there is no weight class level without sex.
        grouping sets (
            (sex, weight_class, equipment),
            (sex, weight_class),
            (sex, equipment),
            (sex),
            (equipment),
            ()
        )

)

select *
from counted
where sex in ('All', 'M', 'F')
    and weight_class != 'Unknown'
    and equipment != 'Other'
