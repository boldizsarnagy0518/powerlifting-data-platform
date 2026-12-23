-- Exclusions only give rows a reason. Per lift, the number of rows must be the same before and
-- after them, and every row that is counted as usable must reach the success rates.

with before_exclusions as (

    select lift, count(*) as lifts
    from {{ ref('int_lift_results') }}
    group by lift

),

after_exclusions as (

    select
        lift,
        sum(lifts) as lifts,
        coalesce(sum(lifts) filter (where status = 'usable'), 0) as usable
    from {{ ref('mart_exclusions') }}
    group by lift

),

used as (

    select lift, count(*) as lifts
    from {{ ref('int_third_attempts') }}
    group by lift

)

select
    lift,
    before_exclusions.lifts as lifts_before,
    after_exclusions.lifts as lifts_after,
    after_exclusions.usable,
    coalesce(used.lifts, 0) as used
from before_exclusions
full join after_exclusions using (lift)
full join used using (lift)
where before_exclusions.lifts is distinct from after_exclusions.lifts
    or after_exclusions.usable is distinct from coalesce(used.lifts, 0)
