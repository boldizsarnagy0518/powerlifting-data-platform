-- Feasibility rule: every lift needs at least 100,000 usable attempt pairs.
-- Switched off for the small test fixtures, which cannot meet it.
{{ config(enabled=var('full_data')) }}

select lifts.lift, count(attempts.result_id) as pairs
from (values ('squat'), ('bench'), ('deadlift')) as lifts (lift)
left join {{ ref('int_third_attempts') }} as attempts
    on lifts.lift = attempts.lift
group by lifts.lift
having count(attempts.result_id) < 100000
