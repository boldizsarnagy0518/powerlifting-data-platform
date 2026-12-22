-- The main result: third-attempt success rate by jump size, for every filter on the page.
-- Groups below the minimum size are left out completely.

select
    concat_ws(
        ' | ', groups.lift, groups.sex, groups.weight_class, groups.equipment,
        groups.second_attempt, groups.jump_bin
    ) as group_id,
    groups.lift,
    groups.sex,
    groups.weight_class,
    coalesce(weight_classes.class_order, 0) as class_order,
    groups.equipment,
    groups.second_attempt,
    groups.jump_bin,
    jump_bins.bin_order,
    groups.attempts,
    groups.successes,
    groups.successes / groups.attempts as success_rate,
    {{ wilson_bound('groups.successes', 'groups.attempts', '-') }} as ci_low,
    {{ wilson_bound('groups.successes', 'groups.attempts', '+') }} as ci_high

from {{ ref('int_third_attempt_groups') }} as groups
inner join {{ ref('jump_bins') }} as jump_bins
    on groups.jump_bin = jump_bins.jump_bin
left join {{ ref('weight_classes') }} as weight_classes
    on groups.sex = weight_classes.sex
    and groups.weight_class = weight_classes.weight_class
where groups.attempts >= {{ var('min_group_size') }}
