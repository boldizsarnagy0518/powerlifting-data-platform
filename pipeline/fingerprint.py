"""Step 2: write keyed hashes of the current release, so that two releases can be compared.

Run with: uv run --env-file .env python -m pipeline.fingerprint

The weekly workflow has to keep something from the last release, and in a public repository
everything it keeps can be downloaded. So we keep no names, only two numbers per result:

- result_key: which result is it? (lifter, meet, event, equipment and division)
- content_hash: what does it say? (bodyweight, attempts, total, place and so on)

Both are HMAC-SHA256 values cut to 64 bits. A plain hash would not be enough: names are
public, so anyone could hash every name and look for matches. Without the key that fails.
"""

import hmac
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from pipeline import config

# The parts of the matching key. docs/DECISIONS.md lists where this key can fail.
KEY_COLUMNS = [
    "Name",
    "Date",
    "Federation",
    "MeetCountry",
    "MeetName",
    "Event",
    "Equipment",
    "Division",
]

# What counts as a change of the result. Age, country and the points formulas are left out:
# they describe the lifter or are derived, and may be recalculated for everybody at once.
CONTENT_COLUMNS = [
    "Sex",
    "BodyweightKg",
    "WeightClassKg",
    "Squat1Kg",
    "Squat2Kg",
    "Squat3Kg",
    "Squat4Kg",
    "Best3SquatKg",
    "Bench1Kg",
    "Bench2Kg",
    "Bench3Kg",
    "Bench4Kg",
    "Best3BenchKg",
    "Deadlift1Kg",
    "Deadlift2Kg",
    "Deadlift3Kg",
    "Deadlift4Kg",
    "Best3DeadliftKg",
    "TotalKg",
    "Place",
    "Tested",
    "Sanctioned",
]


def keyed_hash_sql(text_sql: str) -> str:
    """SQL for the first 64 bits of HMAC-SHA256(key, text).

    HMAC is two nested SHA-256 calls: sha256(outer_pad || sha256(inner_pad || text)).
    DuckDB runs this about 20 times faster than calling Python's hmac for every row.
    tests/test_fingerprint.py checks that both give the same value.
    """
    inner = f"unhex(sha256($inner_pad::blob || encode({text_sql})))"
    return f"('0x' || left(sha256($outer_pad::blob || {inner}), 16))::ubigint"


def key_pads(key: bytes) -> dict[str, bytes]:
    """The two padded keys of the HMAC definition (RFC 2104), for a key of up to 64 bytes."""
    block = key.ljust(64, b"\0")
    return {
        "inner_pad": bytes(byte ^ 0x36 for byte in block),
        "outer_pad": bytes(byte ^ 0x5C for byte in block),
    }


def joined(columns: list[str]) -> str:
    """SQL that joins the columns into one text. Empty values keep their place."""
    parts = ", ".join(f"coalesce({column}::varchar, '')" for column in columns)
    return f"concat_ws('|', {parts})"


def check_key(key: bytes) -> None:
    """Hashes made with another key cannot be compared, so stop if the key has changed."""
    key_id = hmac.digest(key, b"key check", "sha256")[:8].hex()
    key_file = config.FINGERPRINT_DIR / "key_id.txt"
    if key_file.exists() and key_file.read_text(encoding="utf-8") != key_id:
        raise SystemExit(
            f"FINGERPRINT_KEY differs from the key used before. Restore the old key, or "
            f"delete {config.FINGERPRINT_DIR} to start a new comparison baseline."
        )
    key_file.write_text(key_id, encoding="utf-8")


def write_fingerprints(release_id: str, key: bytes, target: Path) -> None:
    unfinished = target.with_suffix(".part")
    with duckdb.connect() as connection:
        # The key is passed as a parameter, so it never appears in SQL text or logs.
        connection.execute(
            f"""
            copy (
                select
                    '{release_id}' as release_id,
                    {keyed_hash_sql(joined(KEY_COLUMNS))} as result_key,
                    {keyed_hash_sql(joined(CONTENT_COLUMNS))} as content_hash
                from read_parquet('{config.RESULTS_FILE.as_posix()}')
            ) to '{unfinished.as_posix()}' (format parquet)
            """,
            key_pads(key),
        )
    unfinished.replace(target)


def main() -> None:
    key_text = os.environ.get("FINGERPRINT_KEY", "")
    if not 32 <= len(key_text) <= 64:
        raise SystemExit("Set FINGERPRINT_KEY to 32-64 characters first, see .env.example")
    key = key_text.encode("utf-8")

    config.FINGERPRINT_DIR.mkdir(parents=True, exist_ok=True)
    check_key(key)

    manifest = json.loads(config.MANIFEST_FILE.read_text(encoding="utf-8"))
    release_id = manifest["release_id"]
    target = config.FINGERPRINT_DIR / f"{release_id}.parquet"
    if target.exists():
        with TemporaryDirectory(dir=config.FINGERPRINT_DIR) as folder, duckdb.connect() as db:
            fresh = Path(folder) / target.name
            write_fingerprints(release_id, key, fresh)
            # Compare counts of each pair so row order is irrelevant and duplicates still count.
            different = db.execute(
                """
                select 1 from (
                    select *, 1 as delta from read_parquet(?)
                    union all
                    select *, -1 as delta from read_parquet(?)
                )
                group by release_id, result_key, content_hash
                having sum(delta) <> 0
                limit 1
                """,
                [str(target), str(fresh)],
            ).fetchone()
        if different:
            raise SystemExit(f"Release {release_id} has different results under the same ID.")
        print(f"Verified existing fingerprints for {release_id}.")
        return
    write_fingerprints(release_id, key, target)

    # Only this release and the one before it are compared.
    for file in config.FINGERPRINT_DIR.glob("*.parquet"):
        if file.stem not in (release_id, manifest["previous_release_id"]):
            file.unlink()
    print(f"Wrote {target}")


if __name__ == "__main__":
    main()
