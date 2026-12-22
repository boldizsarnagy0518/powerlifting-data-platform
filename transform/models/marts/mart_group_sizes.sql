-- How much the minimum group size hides, at the most detailed level of the filters.

select
    second_attempt,
    count(*) as all_groups,
    count(*) filter (where attempts >= {{ var('min_group_size') }}) as shown_groups,
    sum(attempts) as all_attempts,
    coalesce(
        sum(attempts) filter (where attempts >= {{ var('min_group_size') }}), 0
    ) as shown_attempts

from {{ ref('int_third_attempt_groups') }}
where sex != 'All'
    and weight_class != 'All'
    and equipment != 'All'
group by second_attempt
