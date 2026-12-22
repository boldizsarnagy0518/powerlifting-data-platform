-- Feasibility rule: every lift needs at least 100,000 usable attempt pairs.
-- Tagged full_data because the small test fixtures cannot meet it.
{{ config(tags=['full_data']) }}

select lifts.lift, count(attempts.result_id) as pairs
from (values ('squat'), ('bench'), ('deadlift')) as lifts (lift)
left join {{ ref('int_third_attempts') }} as attempts
    on lifts.lift = attempts.lift
group by lifts.lift
having count(attempts.result_id) < 100000
