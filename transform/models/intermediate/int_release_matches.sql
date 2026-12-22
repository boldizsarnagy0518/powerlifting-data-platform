-- One row per result key and content that appears in the current or the previous release.
-- A key can cover several results (about 0.6% do), so results are counted, not joined 1:1.

with releases as (

    select
        current_release.release_id as current_id,
        max(fingerprints.release_id) as previous_id
    from {{ ref('stg_opl__release') }} as current_release
    left join {{ ref('stg_opl__fingerprints') }} as fingerprints
        on fingerprints.release_id < current_release.release_id
    group by current_release.release_id

)

select
    result_key,
    content_hash,
    count(*) filter (where release_id = current_id) as current_count,
    count(*) filter (where release_id = previous_id) as previous_count

from {{ ref('stg_opl__fingerprints') }}
cross join releases
where release_id in (current_id, previous_id)
group by result_key, content_hash
