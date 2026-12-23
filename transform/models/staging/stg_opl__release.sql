-- One row: the release that is loaded now.

select
    release_id,
    -- From the order of release_log.csv. Empty for the first release.
    previous_release_id::varchar as previous_release_id,
    release_date::date as release_date,
    revision,
    sha256,
    size_bytes,
    row_count

from {{ source('opl', 'release') }}
