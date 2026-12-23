-- One row: the current release and how it differs from the previous one.
-- Identical results are matched first. What is left under the same key is paired up as
-- "changed", and the rest was added or removed.

with per_content as (

    select
        result_key,
        current_count,
        previous_count,
        least(current_count, previous_count) as unchanged_count
    from {{ ref('int_release_matches') }}

),

per_key as (

    select
        result_key,
        sum(current_count) as current_count,
        sum(previous_count) as previous_count,
        sum(unchanged_count) as unchanged,
        sum(current_count - unchanged_count) as current_left,
        sum(previous_count - unchanged_count) as previous_left
    from per_content
    group by result_key

),

totals as (

    select
        sum(previous_count) as previous_results,
        sum(unchanged) as unchanged,
        sum(least(current_left, previous_left)) as changed,
        sum(greatest(current_left - previous_left, 0)) as added,
        sum(greatest(previous_left - current_left, 0)) as removed,
        sum(current_count) filter (where current_count > 1) as results_sharing_a_key
    from per_key

),

-- Stays empty when the fingerprints of the previous release are not there.
previous_release as (

    select max(fingerprints.release_id) as release_id
    from {{ ref('stg_opl__fingerprints') }} as fingerprints
    inner join {{ ref('stg_opl__release') }} as current_release
        on fingerprints.release_id = current_release.previous_release_id

)

select
    current_release.release_id,
    current_release.release_date,
    current_release.revision,
    current_release.row_count,
    previous_release.release_id as previous_release_id,
    -- Without a previous release there is nothing to compare, so these stay empty.
    if(previous_release.release_id is null, null, totals.previous_results) as previous_results,
    if(previous_release.release_id is null, null, totals.unchanged) as unchanged,
    if(previous_release.release_id is null, null, totals.changed) as changed,
    if(previous_release.release_id is null, null, totals.added) as added,
    if(previous_release.release_id is null, null, totals.removed) as removed,
    totals.results_sharing_a_key

from {{ ref('stg_opl__release') }} as current_release
cross join previous_release
cross join totals
