-- Why lifts are left out of the main result, counted per lift.

select
    lift,
    coalesce(exclusion_reason, 'usable') as status,
    count(*) as lifts,
    count(*) / sum(count(*)) over (partition by lift) as share_of_lifts

from {{ ref('int_attempt_checks') }}
group by lift, exclusion_reason
