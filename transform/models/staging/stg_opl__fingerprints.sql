-- One row per result and release, with keyed hashes instead of names.

select
    release_id,
    result_key,
    content_hash

from {{ source('opl', 'fingerprints') }}
