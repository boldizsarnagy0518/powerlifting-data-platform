-- One row: the release that is loaded now.

select
    release_id,
    release_date::date as release_date,
    revision,
    sha256,
    size_bytes,
    row_count

from {{ source('opl', 'release') }}
