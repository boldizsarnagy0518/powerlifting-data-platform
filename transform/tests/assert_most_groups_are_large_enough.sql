-- Feasibility rule: most of the groups on the page must reach the minimum size.
{{ config(enabled=var('full_data')) }}

select sum(shown_groups) as shown_groups, sum(all_groups) as all_groups
from {{ ref('mart_group_sizes') }}
having sum(shown_groups) <= sum(all_groups) / 2
